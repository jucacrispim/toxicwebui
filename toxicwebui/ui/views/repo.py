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

"""The summary of one repository: every buildset of it, newest first."""

import datetime

from fastapi import APIRouter, Request
from fastapi.responses import RedirectResponse

from toxiccommon.exceptions import NotEnoughPerms, RepositoryDoesNotExist
from toxiccommon.interfaces import BuilderInterface, BuildSetInterface
from toxiccore.exceptions import ToxicClientException
from toxicwebui.ui import i18n, session
from toxicwebui.ui.status import CANCELLABLE, get_status
from toxicwebui.ui.templating import render
from toxicwebui.ui.utils import (duration_text, format_datetime, humanize,
                                 running_since)
from toxicwebui.ui.views.utils import get_repo

router = APIRouter()

# statuses with nothing to report yet, so the chip is a dashed outline
NO_COLOUR = ('ready', 'no builds', 'no config')

RUNNING = ('running', 'preparing', 'cloning')


def _builder_ids(buildsets):
    """Returns the ids of the builders whose name the payload lacks.

    ``BuildSet.to_dict`` builds the builder of each build from the reference
    it holds, so the name does not come along: only an event carries it.
    """

    ids = set()
    for buildset in buildsets:
        for build in getattr(buildset, 'builds', None) or []:
            builder = getattr(build, 'builder', None)
            if getattr(builder, 'name', ''):
                continue

            builder_id = str(getattr(builder, 'id', '') or '')
            if builder_id:
                ids.add(builder_id)

    return sorted(ids)


async def _builder_names(user, buildsets):
    """Returns ``{builder_id: name}`` for the builds of ``buildsets``.

    The chip of a build is read by builder, and the name is not in the list
    the hole answers with ``summary=False``. One lookup covers the page, and
    it is skipped when the payload already carries the names.
    """

    ids = _builder_ids(buildsets)
    if not ids:
        return {}

    try:
        builders = await BuilderInterface.list(user, id__in=ids)
    except (NotEnoughPerms, RepositoryDoesNotExist, ToxicClientException):
        # the names are a label: a page without them is still the page
        return {}

    return {str(getattr(b, 'id', '')): getattr(b, 'name', '') or ''
            for b in builders}


def _build(build, names, t):
    """Returns what one chip of a buildset row needs.

    The chip is the way into the page of a build from here: on the waterfall
    that door is the block of the cell, and this list has no columns.
    """

    status = getattr(build, 'status', None)
    css_status, icon, label, plain = get_status(status)
    builder = getattr(build, 'builder', None)
    name = getattr(builder, 'name', '') or names.get(
        str(getattr(builder, 'id', '') or ''), '')
    number = getattr(build, 'number', '') or ''

    # the row is read by builder, and the number is what the tooltip carries:
    # a buildset has one build per builder, so the name is the pair of the
    # status in the line. A build whose builder has no name keeps the number
    # it has, which is the only thing left to call it
    if name:
        chip = name
    else:
        chip = t('Build')
        if number:
            chip = '{} #{}'.format(chip, number)

    parts = ('{} #{}'.format(t('Build'), number) if number else t('Build'),
             status)
    title = [str(p) for p in parts if p]

    return {'uuid': str(getattr(build, 'uuid', '') or ''),
            'number': number,
            'builder': name,
            'chip': chip,
            'css': '' if status in NO_COLOUR else css_status,
            'icon': icon,
            'label': label,
            'plain': plain,
            'running': status in RUNNING,
            'cancellable': status in CANCELLABLE,
            'title': ' \u00b7 '.join(title)}


def _buildset(buildset, names, t):
    """Returns what one row of the list needs."""

    status = getattr(buildset, 'status', None)
    css_status, icon, label, plain = get_status(status)
    commit = getattr(buildset, 'commit', '') or ''

    # the hole sends ``created`` and ``commit_date``, and an old buildset may
    # have neither: the start of the build is the fallback for the label
    created = getattr(buildset, 'created', None)
    if not isinstance(created, datetime.datetime):
        created = getattr(buildset, 'started', None)

    builds = getattr(buildset, 'builds', None) or []

    return {'id': str(getattr(buildset, 'id', '')),
            'cancellable': any(getattr(b, 'status', None) in CANCELLABLE
                               for b in builds),
            'title': getattr(buildset, 'title', '') or '',
            'branch': getattr(buildset, 'branch', '') or '',
            'commit': commit[:8],
            'commit_full': commit,
            'when': humanize(created, t=t),
            'started': format_datetime(getattr(buildset, 'started', None)),
            'duration': duration_text(buildset),
            'since': running_since(buildset),
            'status': {'css': css_status, 'icon': icon, 'label': label,
                       'plain': plain},
            'builds': [_build(b, names, t)
                       for b in getattr(buildset, 'builds', None) or []]}


def _repo(repo, name):
    """Returns what the head of the page needs about the repository."""

    css_status, icon, label, plain = get_status(getattr(repo, 'status', None))

    return {'name': name,
            'full_name': getattr(repo, 'full_name', None) or name,
            'url': getattr(repo, 'url', '') or '',
            'enabled': bool(getattr(repo, 'enabled', False)),
            'status': {'css': css_status, 'icon': icon, 'label': label,
                       'plain': plain}}


@router.get('/{owner}/{name}')
async def show_repo(request: Request, owner: str, name: str):
    """Shows the buildsets of one repository.

    The two segments of this route match ``/locale/{code}`` as well, so this
    router has to be included after the locale one. A theme that adds a page
    of two segments lands in the same place.
    """

    user = session.get_user(request)
    if user is None:
        return RedirectResponse('/login', status_code=303)

    full_name = '{}/{}'.format(owner, name)
    repo = await get_repo(user, owner, name)

    t = i18n.translator(i18n.get_locale(request))
    buildsets = await BuildSetInterface.list(user, full_name, summary=False)
    names = await _builder_names(user, buildsets)

    return render(request, 'repo.html',
                  {'repo': _repo(repo, name),
                   'buildsets': [_buildset(b, names, t) for b in buildsets],
                   'build_url': '/{}/build/'.format(full_name),
                   'waterfall_url': '/{}/waterfall'.format(full_name),
                   'settings_url': '/{}/settings'.format(full_name),
                   'rerun_url': '/{}/waterfall/rerun'.format(full_name),
                   'cancel_url': '/{}/buildset/'.format(full_name),
                   'stream_url': '/{}/stream'.format(full_name)})
