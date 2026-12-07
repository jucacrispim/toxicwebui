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

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import RedirectResponse

from toxiccommon.exceptions import NotEnoughPerms, RepositoryDoesNotExist
from toxiccommon.interfaces import WaterfallInterface
from toxicwebui.ui import i18n, session, utils
from toxicwebui.ui.status import get_status
from toxicwebui.ui.templating import render

router = APIRouter()

# a build that did not start yet has no colour, only the dashed border
NO_COLOUR = ('pending', 'ready', 'no builds', 'no config')

# statuses the stylesheet paints as a striped square
RUNNING = ('running', 'preparing', 'cloning')


def _square(build):
    """Returns the classes and the colour of one build square."""

    status = getattr(build, 'status', None)
    css_status, _, label, _ = get_status(status)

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
            'label': label, 'title': ' \u00b7 '.join(title)}


def _row(buildset, builders):
    """Returns one row of the table, with a cell per builder."""

    by_builder = {}
    for build in getattr(buildset, 'builds', None) or []:
        by_builder[str(build.builder.id)] = build

    cells = []
    for builder in builders:
        build = by_builder.get(str(builder.id))
        cells.append(_square(build) if build else {'empty': True})

    return {'id': str(buildset.id),
            'title': getattr(buildset, 'title', '') or '',
            'branch': getattr(buildset, 'branch', '') or '',
            'commit': (getattr(buildset, 'commit', '') or '')[:8],
            'duration': _duration(buildset),
            'cells': cells}


def _duration(buildset):
    """Returns the buildset duration as text.

    ``total_time`` is empty while the buildset runs, so a buildset without
    it counts from ``started``.
    """

    if getattr(buildset, 'total_time', None):
        return utils.format_duration(buildset.total_time)

    return utils.format_duration(utils.seconds_since(
        getattr(buildset, 'started', None)))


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
    except RepositoryDoesNotExist:
        raise HTTPException(status_code=404)
    except NotEnoughPerms:
        raise HTTPException(status_code=403)

    t = i18n.translator(i18n.get_locale(request))
    buildsets = list(getattr(waterfall, 'buildsets', None) or [])
    builders = list(getattr(waterfall, 'builders', None) or [])
    rows = [_row(buildset, builders) for buildset in buildsets]

    return render(request, 'waterfall.html',
                  {'repo_name': full_name,
                   'builders': builders,
                   'rows': rows,
                   'last_buildset': _last_buildset(buildsets, t),
                   'summary': t.ngettext('%(num)s buildset',
                                         '%(num)s buildsets', len(rows))})
