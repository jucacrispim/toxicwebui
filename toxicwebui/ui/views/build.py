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

"""One build of a repository, with the output of each of its steps."""

import asyncio

from fastapi import APIRouter, HTTPException, Request, WebSocket
from fastapi.responses import RedirectResponse

from toxiccommon.exceptions import NotEnoughPerms
from toxiccommon.interfaces import BuildInterface, StepInterface
from toxiccore.exceptions import ToxicClientException
from toxicwebui.ui import session, stream, utils
from toxicwebui.ui.status import CANCELLABLE, get_status
from toxicwebui.ui.templating import render
from toxicwebui.ui.views.utils import repository_full_name

router = APIRouter()

# the step that broke the build, and the one that is running now: both are
# what the reader came to see, so they start open
OPEN = ('fail', 'exception', 'warning', 'running')


async def _outputs(user, steps):
    """Returns the output of each step, in the order the steps came.

    ``Build.get`` sends the build output and not the output of each step, so
    the page that shows one terminal per step asks the hole for them. A step
    that the hole cannot answer for is a step without output: the rest of
    the page is still worth showing.
    """

    return await asyncio.gather(
        *(StepInterface.get(user, step.uuid) for step in steps),
        return_exceptions=True)


def _step(step, output):
    """Returns what one step block of the page needs."""

    status = getattr(step, 'status', None)
    css_status, icon, label, plain = get_status(status)

    return {'uuid': str(getattr(step, 'uuid', '') or ''),
            'name': getattr(step, 'name', '') or '',
            'command': getattr(step, 'command', '') or '',
            'css': css_status,
            'icon': icon,
            'label': label,
            'plain': plain,
            'output': getattr(output, 'output', '') or '',
            'duration': utils.format_duration(
                getattr(step, 'total_time', None)),
            'open': status in OPEN}


def _build(build):
    """Returns what the card of the page needs."""

    status = getattr(build, 'status', None)
    css_status, icon, label, plain = get_status(status)
    commit = getattr(build, 'commit', '') or ''
    branch = (getattr(build, 'commit_branch', '')
              or getattr(build, 'branch', ''))
    builder = getattr(build, 'builder', None)
    steps = list(getattr(build, 'steps', None) or [])

    return {'uuid': str(getattr(build, 'uuid', '') or ''),
            'number': getattr(build, 'number', '') or '',
            'cancellable': status in CANCELLABLE,
            'status': {'css': css_status, 'icon': icon, 'label': label,
                       'plain': plain},
            'builder': getattr(builder, 'name', '') or '',
            'builder_id': str(getattr(builder, 'id', '') or ''),
            'started': utils.format_datetime(getattr(build, 'started', None)),
            'duration': utils.duration_text(build),
            'since': utils.running_since(build),
            'steps': len(steps),
            'commit': commit[:8],
            'commit_full': commit,
            'title': getattr(build, 'commit_title', '') or '',
            'author': getattr(build, 'commit_author', '') or '',
            'branch': branch}


@router.get('/{owner}/{name}/build/{uuid}')
async def show_build(request: Request, owner: str, name: str, uuid: str):
    user = session.get_user(request)
    if user is None:
        return RedirectResponse('/login', status_code=303)

    try:
        build = await BuildInterface.get(user, uuid)
    except NotEnoughPerms:
        raise HTTPException(status_code=403)
    except ToxicClientException:
        # the hole has no code for a build that does not exist, so an
        # unknown uuid and a broken request look the same from here
        raise HTTPException(status_code=404)

    full_name = '{}/{}'.format(owner, name)
    if repository_full_name(getattr(build, 'repository', None)) != full_name:
        raise HTTPException(status_code=404)

    steps = list(getattr(build, 'steps', None) or [])
    outputs = await _outputs(user, steps)
    blocks = [_step(step, output) for step, output in zip(steps, outputs)]

    return render(request, 'build.html',
                  {'repo_name': full_name,
                   'repo_short': name,
                   'build': _build(build),
                   'steps': blocks,
                   'repo_url': '/{}'.format(full_name),
                   'waterfall_url': '/{}/waterfall'.format(full_name),
                   'rerun_url': '/{}/waterfall/rerun'.format(full_name),
                   'cancel_url': '/{}/build/{}/cancel'.format(
                       full_name, build.uuid),
                   'stream_url': '/{}/build/{}/stream'.format(
                       full_name, build.uuid)})


@router.get('/{owner}/{name}/build/{uuid}/step/{step_uuid}')
async def show_step(request: Request, owner: str, name: str, uuid: str,
                    step_uuid: str):
    """One step of a build, with its whole output.

    The step comes from the build of the path, so a step of another build
    of the repository is not reachable under this url.
    """

    user = session.get_user(request)
    if user is None:
        return RedirectResponse('/login', status_code=303)

    try:
        build = await BuildInterface.get(user, uuid)
    except NotEnoughPerms:
        raise HTTPException(status_code=403)
    except ToxicClientException:
        raise HTTPException(status_code=404)

    full_name = '{}/{}'.format(owner, name)
    if repository_full_name(getattr(build, 'repository', None)) != full_name:
        raise HTTPException(status_code=404)

    steps = list(getattr(build, 'steps', None) or [])
    if not any(str(getattr(s, 'uuid', '')) == step_uuid for s in steps):
        raise HTTPException(status_code=404)

    try:
        step = await StepInterface.get(user, step_uuid)
    except NotEnoughPerms:
        raise HTTPException(status_code=403)
    except ToxicClientException:
        raise HTTPException(status_code=404)

    if repository_full_name(getattr(step, 'repository', None)) != full_name:
        raise HTTPException(status_code=404)

    block = _step(step, step)
    block['builder'] = getattr(build.builder, 'name', '') or ''
    block['started'] = utils.format_datetime(
        getattr(step, 'started', None))

    return render(request, 'step.html',
                  {'repo_name': full_name,
                   'repo_short': name,
                   'build': _build(build),
                   'step': block,
                   'repo_url': '/{}'.format(full_name),
                   'build_url': '/{}/build/{}'.format(full_name, build.uuid),
                   'waterfall_url': '/{}/waterfall'.format(full_name),
                   'stream_url': '/{}/build/{}/stream'.format(
                       full_name, build.uuid)})


@router.websocket('/{owner}/{name}/build/{uuid}/stream')
async def stream_build(websocket: WebSocket, owner: str, name: str,
                       uuid: str):
    """Forwards the events of the repository to the page of a build.

    The uuid is only in the path so the url of the page is the one the page
    opens, the subscription is of the whole repository: the output of the
    step arrives as an event, and the master has no queue per build.
    """

    user = session.get_user(websocket)
    await stream.serve_repository(websocket, user,
                                  '{}/{}'.format(owner, name),
                                  stream.BUILD_EVENTS)
