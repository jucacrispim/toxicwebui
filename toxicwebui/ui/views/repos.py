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

"""The repository list, which is the home page."""

import datetime

from fastapi import APIRouter, Request, WebSocket
from fastapi.responses import RedirectResponse

from toxiccommon.interfaces import RepositoryInterface
from toxicwebui.ui import i18n, session, stream
from toxicwebui.ui.status import get_status
from toxicwebui.ui.templating import render
from toxicwebui.ui.utils import humanize
from toxicwebui.utils import timing, timing_start

router = APIRouter()

# the list follows the events of the whole account, so it asks for one queue
# and not one per repository
STREAM_URL = '/stream'


def _buildset_finish(buildset):
    """Returns when the buildset finished, or started if it did not.

    The hole sends ``started`` and ``total_time``, never the finish time.
    """

    started = getattr(buildset, 'started', None)
    total_time = getattr(buildset, 'total_time', None)

    if not isinstance(started, datetime.datetime):
        return None, ''

    if not total_time:
        return started, 'buildset started'

    return started + datetime.timedelta(seconds=total_time), \
        'buildset finished'


def _card(repo, t):
    """Returns what the template needs about one repository.

    The status label and the ``when`` label are msgids, translated by the
    template, so a card is a plain dict here.
    """

    buildset = getattr(repo, 'last_buildset', None)
    css_status, icon, label, plain = get_status(getattr(repo, 'status', None))
    commit = getattr(buildset, 'commit', '') or ''
    when, when_label = _buildset_finish(buildset)
    full_name = getattr(repo, 'full_name', None) or ''
    # a card without a name is still a card: the page of a repository without
    # a name would break the template, and the last part of the full name is
    # the name the reader knows
    name = getattr(repo, 'name', None) or full_name.split('/')[-1]
    full_name = full_name or name

    return {'id': str(repo.id),
            'name': name,
            'full_name': full_name,
            'url': '/{}/waterfall'.format(full_name),
            'summary_url': '/{}'.format(full_name),
            'settings_url': '/{}/settings'.format(full_name),
            'enabled': repo.enabled,
            'status': {'css': css_status, 'icon': icon, 'label': label,
                       'plain': plain},
            'has_builds': bool(commit),
            'commit': commit[:7],
            'commit_full': commit,
            'title': getattr(buildset, 'title', '') or '',
            'when': humanize(when, t=t),
            'when_label': when_label}


def _summary(cards, t):
    """Returns the line under the page title."""

    enabled = sum(1 for c in cards if c['enabled'])
    failing = sum(1 for c in cards if c['status']['css'] in ('fail',
                                                             'exception'))
    running = sum(1 for c in cards if c['status']['css'] == 'running')

    parts = [t.ngettext('%(num)s enabled', '%(num)s enabled', enabled)]
    if failing:
        parts.append(t.ngettext('%(num)s failing', '%(num)s failing', failing))
    if running:
        parts.append(t.ngettext('%(num)s running', '%(num)s running', running))

    return ' \u00b7 '.join(parts)


@router.get('/')
async def list_repos(request: Request):
    """Shows the repositories of the account that are enabled.

    A disabled repository is a clone nobody builds: it belongs to the page
    that manages them, not to the list of what is running. The filter is the
    one of the hole, so the disabled ones do not cross the network.
    """

    user = session.get_user(request)
    if user is None:
        return RedirectResponse('/login', status_code=303)

    t = i18n.translator(i18n.get_locale(request))
    mark = timing_start()
    repos = await RepositoryInterface.list(user, enabled=True)
    timing(mark, 'GET / repo-list')
    cards = [_card(repo, t) for repo in repos]

    return render(request, 'repos.html',
                  {'cards': cards, 'summary': _summary(cards, t),
                   'stream_url': STREAM_URL})


@router.websocket(STREAM_URL)
async def stream_account(websocket: WebSocket):
    """Forwards the buildset events of the account to the repository list.

    Every event carries the repository dict and the whole buildset, so the
    script paints the card without asking anything else.
    """

    user = session.get_user(websocket)
    if user is None:
        await websocket.close(code=stream.WS_UNAUTHORIZED)
        return

    await websocket.accept()
    subscriber = await stream.subscribe(user, None, stream.ACCOUNT_EVENTS)
    await stream.forward(websocket, subscriber)
