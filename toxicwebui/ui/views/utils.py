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

"""What the views that read a repository or a slave share."""

from fastapi import Request
from fastapi.responses import JSONResponse, RedirectResponse

from toxiccommon.exceptions import NotEnoughPerms, RepositoryDoesNotExist
from toxiccommon.interfaces import RepositoryInterface, SlaveInterface
from toxiccore.exceptions import ToxicClientException
from toxicwebui.ui import session
from toxicwebui.ui.views import http_exception

# the pages of the management of the account, which are the tabs of each
# other and the place a delete goes back to
MANAGE_REPOS_URL = '/settings/repositories'
MANAGE_SLAVES_URL = '/settings/slaves'

REFUSALS = (RepositoryDoesNotExist, NotEnoughPerms)


def wants_json(request):
    """Tells if the caller reads json instead of a page.

    The forms of a page work without javascript, so the route answers the
    same either way: a redirect when the browser asks, and the data that
    changed when the script does. The script is what sends the header.
    """

    return 'application/json' in request.headers.get('accept', '')


def login_response(request):
    """Answers a caller with no session.

    The script reads the 401 and sends the browser to the login page. A form
    without javascript follows the redirect, as every other page does.
    """

    if wants_json(request):
        return JSONResponse({'error': 'Not signed in'}, status_code=401)

    return RedirectResponse('/login', status_code=303)


def full_name(owner, name):
    """Returns ``owner/name``, which is how a repository or a slave is read.

    ``User.name`` is a property of the document that returns the username,
    and the test doubles have only the username, so both are read here.
    """

    owner_name = getattr(owner, 'name', None) or owner.username
    return '{}/{}'.format(owner_name, name)


def repository_full_name(repository):
    """Returns ``owner/name`` of the repository a build or buildset holds.

    ``repository`` has no entry in the references of ``BuildInterface``, so
    it arrives as the plain dict the master sent and not as an object.
    """

    if isinstance(repository, dict):
        return repository.get('full_name') or ''

    return getattr(repository, 'full_name', None) or ''


async def get_repo(user, owner, name):
    """Returns the repository the path names, or raises the page status.

    The crumb and the title of a page say owner/name, and a link that lands
    with another name would show one repository under the heading of the
    other.
    """

    wanted = '{}/{}'.format(owner, name)
    try:
        repo = await RepositoryInterface.get(user, repo_name_or_id=wanted)
    except REFUSALS as exc:
        raise http_exception(exc) from exc

    if getattr(repo, 'full_name', None) not in (None, wanted):
        raise http_exception(RepositoryDoesNotExist())

    return repo


async def get_slave(user, owner, name):
    """Returns the slave the path names, or raises the page status.

    A slave that does not exist reaches the ui as a generic failure of the
    hole: only a missing repository has a status of its own there. The
    slave is looked up by the full name, which is what the hole matches.
    """

    wanted = '{}/{}'.format(owner, name)
    try:
        slave = await SlaveInterface.get(user, slave_name_or_id=wanted)
    except NotEnoughPerms as exc:
        raise http_exception(exc) from exc
    except (RepositoryDoesNotExist, ToxicClientException) as exc:
        raise http_exception(RepositoryDoesNotExist()) from exc

    if getattr(slave, 'full_name', None) not in (None, wanted):
        raise http_exception(RepositoryDoesNotExist())

    return slave


def slave_address(slave):
    """Returns ``host:port`` of ``slave``, or an empty string."""

    host = getattr(slave, 'host', None)
    port = getattr(slave, 'port', None)

    if not host:
        return ''

    return '{}:{}'.format(host, port) if port else str(host)


def add_form_response(request, render_form):
    """Answers the empty form of a resource, or sends the reader to login.

    The add form of a repository and the one of a slave are the same page
    with different fields: what they share is asking for the session before
    rendering anything.
    """

    if session.get_user(request) is None:
        return login_response(request)

    return render_form(request)


async def name_available_response(request, is_free):
    """Answers if the name of the query string is free for the account.

    The add forms of a repository and of a slave ask this while the reader
    types, and both questions are the same: ``is_free`` is the check of the
    resource. A name is unique inside an owner, so the same name in another
    account is free.
    """

    user = session.get_user(request)
    if user is None:
        return JSONResponse({'error': 'Not signed in'}, status_code=401)

    name = (request.query_params.get('name') or '').strip()
    if not name:
        return JSONResponse({'error': 'The name is required.'},
                            status_code=400)

    return JSONResponse({'available': await is_free(user, name)})


def name_available_handler(is_free):
    """Returns the route that answers the name check of a resource.

    The add form of a repository and the one of a slave ask the same
    question while the reader types, with the check of their own resource,
    so the route is one and the check is a parameter.
    """

    async def handler(request: Request):
        """Answers if the name of the query string is free for the account."""

        return await name_available_response(request, is_free)

    return handler


async def set_enabled(repo, enabled):
    """Turns ``repo`` on or off and calls the hole only when it changes."""

    try:
        if enabled and not repo.enabled:
            await repo.enable()
        elif not enabled and repo.enabled:
            await repo.disable()
    except NotEnoughPerms as exc:
        raise http_exception(exc) from exc
