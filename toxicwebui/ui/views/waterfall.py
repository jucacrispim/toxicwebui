# -*- coding: utf-8 -*-

# Copyright 2026 Juca Crispim <juca@poraodojuca.net>

# This file is part of toxicbuild.

# toxicbuild is free software: you can redistribute it and/or modify
# it under the terms of the GNU Affero General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.

# toxicbuild is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU Affero General Public License for more details.

# You should have received a copy of the GNU Affero General Public License
# along with toxicbuild. If not, see <http://www.gnu.org/licenses/>.

"""The waterfall: one row per buildset, one column per builder."""

import datetime

from fastapi import APIRouter, Request, WebSocket
from fastapi.responses import JSONResponse, RedirectResponse

from toxiccommon.exceptions import NotEnoughPerms, RepositoryDoesNotExist
from toxiccommon.interfaces import (BuildSetInterface, RepositoryInterface,
                                    WaterfallInterface)
from toxiccore.exceptions import ToxicClientException
from toxicwebui.ui import i18n, session, stream, utils
from toxicwebui.ui.forms import read_form
from toxicwebui.ui.status import CANCELLABLE, get_status
from toxicwebui.ui.templating import render
from toxicwebui.ui.views import http_exception

router = APIRouter()

# statuses with nothing to report yet, so the square is a dashed outline. A
# pending build is not one of them: it is queued and shows its own colour
NO_COLOUR = ('ready', 'no builds', 'no config')

# statuses the stylesheet paints as a striped square
RUNNING = ('running', 'preparing', 'cloning')


def _step(step):
    """Returns what one step block of a build needs."""

    status = getattr(step, 'status', None)
    css_status, _, label, _ = get_status(status)

    return {'name': getattr(step, 'name', '') or '',
            'uuid': str(getattr(step, 'uuid', '') or ''),
            'css': css_status,
            'label': label,
            'duration': utils.duration_text(step),
            'since': utils.running_since(step)}


def _builder_status(buildsets, builder):
    """Returns the status of the newest build of ``builder``.

    The buildsets come newest first, so the first build of that builder is
    the one that paints the column. A status with no colour leaves the
    header plain, the same way it leaves the square dashed.
    """

    builder_id = str(getattr(builder, 'id', ''))
    for buildset in buildsets:
        for build in getattr(buildset, 'builds', None) or []:
            if str(getattr(build.builder, 'id', '')) != builder_id:
                continue

            status = getattr(build, 'status', None)
            if status in NO_COLOUR:
                return ''
            return get_status(status)[0]

    return ''


def _square(build):
    """Returns what one cell of a build needs.

    The same dict feeds the two shapes of the cell: the square of the small
    screen and the stack of blocks of the big one. The stylesheet picks.
    """

    status = getattr(build, 'status', None)
    css_status, _, label, _ = get_status(status)
    # a status with nothing to report is a dashed square, and the block of
    # that same status still needs a colour to paint itself
    block_css = css_status

    classes = ['square']
    if status in RUNNING:
        classes.append('is-running')
    elif status in NO_COLOUR:
        classes.append('is-pending')
        css_status = ''

    parts = (getattr(build.builder, 'name', None), status,
             utils.format_duration(getattr(build, 'total_time', None)))
    title = [str(p) for p in parts if p]

    return {'empty': False, 'class': ' '.join(classes), 'css': css_status,
            'label': label, 'title': ' \u00b7 '.join(title),
            'builder': str(build.builder.id),
            'running': status in RUNNING,
            'cancellable': status in CANCELLABLE,
            'block_css': block_css,
            'number': getattr(build, 'number', '') or '',
            'build_uuid': str(getattr(build, 'uuid', '') or ''),
            'duration': utils.duration_text(build),
            'since': utils.running_since(build),
            'steps': [_step(s) for s in getattr(build, 'steps', None) or []]}


def _row(buildset, builders):
    """Returns one row of the table, with a cell per builder."""

    by_builder = {}
    for build in getattr(buildset, 'builds', None) or []:
        by_builder[str(build.builder.id)] = build

    cells = []
    for builder in builders:
        build = by_builder.get(str(builder.id))
        if build:
            cells.append(_square(build))
        else:
            cells.append({'empty': True, 'builder': str(builder.id)})

    commit = getattr(buildset, 'commit', '') or ''
    builds = getattr(buildset, 'builds', None) or []

    return {'id': str(buildset.id),
            'title': getattr(buildset, 'title', '') or '',
            'branch': getattr(buildset, 'branch', '') or '',
            'commit': commit[:8],
            'commit_full': commit,
            'cancellable': any(getattr(b, 'status', None) in CANCELLABLE
                               for b in builds),
            'duration': utils.duration_text(buildset),
            'since': utils.running_since(buildset),
            'cells': cells}


def _last_buildset(buildsets, t):
    """Returns what the page head says about the newest buildset."""

    if not buildsets:
        return None

    buildset = buildsets[0]
    created = getattr(buildset, 'created', None)
    if not isinstance(created, datetime.datetime):
        created = getattr(buildset, 'started', None)

    return {'branch': getattr(buildset, 'branch', '') or '',
            'when': utils.humanize(created, t=t)}


def _requested_branch(request):
    """Returns the branch in the query string, or ``None``."""

    return request.query_params.get('branch') or None


def _json_error(status, message):
    """Returns the error body the script expects from the rerun route."""

    return JSONResponse({'detail': message}, status_code=status)


async def _build_url(user, full_name, branch, builder, named_tree):
    """Returns the page of the build a rerun created, or ``None``.

    The master publishes the new buildset on the stream and answers the
    request that created it, so the two are two sources for the same news.
    The page follows this answer: waiting for the event decides the
    navigation by which one arrives first.
    """

    if not builder or not named_tree:
        return None

    buildsets = await BuildSetInterface.list(user, full_name, summary=False,
                                             branch=branch)
    for buildset in buildsets:
        if getattr(buildset, 'commit', None) != named_tree:
            continue

        for build in getattr(buildset, 'builds', None) or []:
            if str(getattr(build.builder, 'id', '')) != builder:
                continue
            return '/{}/build/{}'.format(full_name, build.uuid)

    return None


@router.get('/{owner}/{name}/waterfall')
async def show_waterfall(request: Request, owner: str, name: str):
    user = session.get_user(request)
    if user is None:
        return RedirectResponse('/login', status_code=303)

    full_name = '{}/{}'.format(owner, name)
    branch = _requested_branch(request)

    try:
        waterfall = await WaterfallInterface.get(user, full_name,
                                                 branch=branch)
    except (RepositoryDoesNotExist, NotEnoughPerms) as exc:
        raise http_exception(exc) from exc

    t = i18n.translator(i18n.get_locale(request))
    buildsets = list(getattr(waterfall, 'buildsets', None) or [])
    builders = list(getattr(waterfall, 'builders', None) or [])
    rows = [_row(buildset, builders) for buildset in buildsets]
    columns = [{'id': str(getattr(builder, 'id', '')),
                'name': getattr(builder, 'name', ''),
                'css': _builder_status(buildsets, builder)}
               for builder in builders]

    return render(request, 'waterfall.html',
                  {'repo_name': full_name,
                   'repo_short': name,
                   'builders': builders,
                   'columns': columns,
                   'rows': rows,
                   'repo_url': '/{}'.format(full_name),
                   'build_url': '/{}/build/'.format(full_name),
                   'rerun_url': '/{}/waterfall/rerun'.format(full_name),
                   'cancel_url': '/{}/buildset/'.format(full_name),
                   'stream_url': '/{}/stream'.format(full_name),
                   'last_buildset': _last_buildset(buildsets, t)})


@router.post('/{owner}/{name}/waterfall/rerun')
async def rerun(request: Request, owner: str, name: str):
    """Schedules a buildset, or one builder of it, again.

    The answer is json because the page asks for it with fetch. A redirect
    here would be followed by fetch and the script would read the login page
    as a success, so a missing session is a 401.
    """

    user = session.get_user(request)
    if user is None:
        return _json_error(401, 'Not signed in')

    form = await read_form(request)
    branch = form.get('branch')
    if not branch:
        return _json_error(400, 'Missing branch')

    builder = form.get('builder') or None
    named_tree = form.get('named_tree') or None
    full_name = '{}/{}'.format(owner, name)

    try:
        repo = await RepositoryInterface.get(user, repo_name_or_id=full_name)
        await repo.start_build(branch, builder, named_tree)
    except RepositoryDoesNotExist:
        return _json_error(404, 'Repository not found')
    except NotEnoughPerms:
        return _json_error(403, 'Not enough permissions')

    answer = {'rerun': 'build' if builder else 'buildset'}
    try:
        url = await _build_url(user, full_name, branch, builder, named_tree)
    except (NotEnoughPerms, RepositoryDoesNotExist, ToxicClientException):
        # the build is already scheduled and the search only says where to
        # open it, so a failure of the search is not a failure of the rerun
        url = None

    if url:
        answer['url'] = url

    return answer


@router.websocket('/{owner}/{name}/stream')
async def stream_events(websocket: WebSocket, owner: str, name: str):
    """Forwards the events of a repository to the page."""

    user = session.get_user(websocket)
    await stream.serve_repository(websocket, user,
                                  '{}/{}'.format(owner, name))
