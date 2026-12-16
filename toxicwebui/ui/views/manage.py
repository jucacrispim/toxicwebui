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

"""Management of the repositories of the account."""

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse, RedirectResponse

from toxiccommon.exceptions import NotEnoughPerms, RepositoryDoesNotExist
from toxiccommon.interfaces import RepositoryInterface
from toxiccore.utils import create_validation_string
from toxicwebui.ui import session
from toxicwebui.ui.config import get_cookie_secret, get_settings
from toxicwebui.ui.forms import read_form
from toxicwebui.ui.templating import render
from toxicwebui.ui.views import http_exception

router = APIRouter()

# the same path the old ui used, so a bookmark of the settings page still
# lands here
MANAGE_URL = '/settings/repositories'

# the import entries of the menu and the setting that holds each url
IMPORT_URLS = (('github', 'GITHUB_IMPORT_URL'),
               ('gitlab', 'GITLAB_IMPORT_URL'),
               ('bitbucket', 'BITBUCKET_IMPORT_URL'))


def _wants_json(request):
    """Tells if the caller reads json instead of a page."""

    return 'application/json' in request.headers.get('accept', '')


def _login(request):
    """Answers a caller with no session.

    The script reads the 401 and sends the browser to the login page. A form
    without javascript follows the redirect, as every other page does.
    """

    if _wants_json(request):
        return JSONResponse({'error': 'Not signed in'}, status_code=401)

    return RedirectResponse('/login', status_code=303)


def _import_urls(user):
    """Returns the url of each entry of the import menu.

    The user id goes signed in the ``state`` parameter, the same way the old
    ui did it, so the integrations service knows who is importing without
    trusting a cookie.
    """

    settings = get_settings()
    state = create_validation_string(get_cookie_secret(), str(user.id))

    urls = {}
    for name, setting in IMPORT_URLS:
        url = getattr(settings, setting, None)
        urls[name] = url.format(state=state) if url else '#'

    return urls


def _row(repo):
    """Returns what one row of the management page needs."""

    full_name = getattr(repo, 'full_name', None) or ''
    name = getattr(repo, 'name', None) or full_name.split('/')[-1]
    full_name = full_name or name

    return {'name': name,
            'full_name': full_name,
            'url': getattr(repo, 'url', '') or '',
            'enabled': bool(getattr(repo, 'enabled', False)),
            'summary_url': '/{}'.format(full_name),
            'settings_url': '/{}/settings'.format(full_name),
            'enable_url': '{}/{}/enabled'.format(MANAGE_URL, full_name)}


async def _get(user, owner, name):
    """Returns the repository the path names, or raises the page status."""

    full_name = '{}/{}'.format(owner, name)
    try:
        repo = await RepositoryInterface.get(user, repo_name_or_id=full_name)
    except (RepositoryDoesNotExist, NotEnoughPerms) as exc:
        raise http_exception(exc) from exc

    # the row switches one repository, and a path that lands here with
    # another name would turn on or off somebody else's repository
    if getattr(repo, 'full_name', None) not in (None, full_name):
        raise http_exception(RepositoryDoesNotExist())

    return repo


@router.get(MANAGE_URL)
async def manage_repos(request: Request):
    """Shows every repository of the account, enabled or not.

    The home shows only the enabled ones, so the filter stays there. Here a
    disabled repository is the thing the reader came to turn on.
    """

    user = session.get_user(request)
    if user is None:
        return _login(request)

    repos = await RepositoryInterface.list(user)
    rows = [_row(repo) for repo in repos]
    enabled = sum(1 for row in rows if row['enabled'])

    return render(request, 'manage_repos.html',
                  {'repos': rows, 'total': len(rows), 'enabled': enabled,
                   'disabled': len(rows) - enabled,
                   'import_urls': _import_urls(user),
                   'manage_url': MANAGE_URL})


@router.post('/settings/repositories/{owner}/{name}/enabled')
async def set_enabled(request: Request, owner: str, name: str):
    """Turns one repository on or off from its row.

    The switch sends only the box, and the answer carries the state the
    server kept: the script paints the counts from the rows it already has,
    so nothing else has to come back.
    """

    user = session.get_user(request)
    if user is None:
        return _login(request)

    repo = await _get(user, owner, name)
    form = await read_form(request)
    enabled = 'enabled' in form

    try:
        if enabled and not repo.enabled:
            await repo.enable()
        elif not enabled and repo.enabled:
            await repo.disable()
    except NotEnoughPerms as exc:
        raise http_exception(exc) from exc

    if _wants_json(request):
        return JSONResponse({'enabled': enabled})

    return RedirectResponse(MANAGE_URL, status_code=303)
