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

"""Adding a repository, and the settings of one."""

from fastapi import APIRouter, Request
from fastapi.responses import RedirectResponse

from toxiccommon.exceptions import NotEnoughPerms, RepositoryDoesNotExist
from toxiccommon.interfaces import RepositoryInterface, SlaveInterface
from toxicwebui.ui import session
from toxicwebui.ui.forms import read_form
from toxicwebui.ui.templating import render
from toxicwebui.ui.views import http_exception

router = APIRouter()

# the poller reads the clone every UPDATE_SECONDS, and this ui never asks for
# another interval
UPDATE_SECONDS = 10

VCS_TYPE = 'git'

# the only page that reads and writes the repository itself, so a failure of
# the hole is a page and not a detail
REFUSALS = (RepositoryDoesNotExist, NotEnoughPerms)


def _form(name='', url='', enabled=True):
    """Returns the values the general card shows."""

    return {'name': name, 'url': url, 'enabled': bool(enabled)}


def _head(repo, name, full_name):
    """Returns what the head of the settings page needs."""

    return {'name': name,
            'full_name': full_name,
            'url': getattr(repo, 'url', '') or '',
            'enabled': bool(getattr(repo, 'enabled', False))}


def _render_add(request, form, error=None, status=200):
    """Renders the form that adds a repository."""

    return render(request, 'repo_add.html',
                  {'form': form, 'error': error, 'is_new': True,
                   'action': '/repository/add', 'cancel_url': '/'},
                  status_code=status)


def _render_settings(request, repo, owner, name, form, error=None,
                     status=200):
    """Renders the settings of one repository."""

    full_name = '{}/{}'.format(owner, name)

    return render(request, 'repo_settings.html',
                  {'repo': _head(repo, name, full_name),
                   'form': form,
                   'error': error,
                   'is_new': False,
                   'action': '/{}/settings'.format(full_name),
                   'cancel_url': '/{}'.format(full_name),
                   'delete_url': '/{}/settings/delete'.format(full_name),
                   'summary_url': '/{}'.format(full_name),
                   'waterfall_url': '/{}/waterfall'.format(full_name)},
                  status_code=status)


async def _name_is_free(user, name):
    """Tells if the user has no repository called ``name``.

    The master has no unique index on the name of a repository, so this is
    the only check between the reader and a second ``root/tupi``.
    """

    try:
        await RepositoryInterface.get(user, repo_name=name)
    except RepositoryDoesNotExist:
        return True

    return False


async def _get(user, owner, name):
    """Returns the repository the path names, or raises the page status."""

    full_name = '{}/{}'.format(owner, name)
    try:
        repo = await RepositoryInterface.get(user, repo_name_or_id=full_name)
    except REFUSALS as exc:
        raise http_exception(exc) from exc

    # the crumb and the title of the page say owner/name, and a link that
    # lands here with another name would show one repository settings under
    # the heading of the other
    if getattr(repo, 'full_name', None) not in (None, full_name):
        raise http_exception(RepositoryDoesNotExist())

    return repo


def _login():
    return RedirectResponse('/login', status_code=303)


@router.get('/repository/add')
async def show_add(request: Request):
    """Shows the empty form of a new repository."""

    if session.get_user(request) is None:
        return _login()

    return _render_add(request, _form())


@router.post('/repository/add')
async def do_add(request: Request):
    """Adds the repository the form asks for.

    A new repository gets every slave of the account, the same set the old
    ui gave it: a repository with no slave creates no build.
    """

    user = session.get_user(request)
    if user is None:
        return _login()

    form_in = await read_form(request)
    name = form_in.get('name', '').strip()
    url = form_in.get('url', '').strip()
    enabled = 'enabled' in form_in
    form = _form(name, url, enabled)

    error = None
    if not name or not url:
        error = 'The name and the url are required.'
    elif not await _name_is_free(user, name):
        error = 'A repository with this name already exists.'

    if error:
        return _render_add(request, form, error, status=400)

    try:
        slaves = [slave.name for slave in await SlaveInterface.list(user)]
        repo = await RepositoryInterface.add(
            user, name, url, user, VCS_TYPE, update_seconds=UPDATE_SECONDS,
            slaves=slaves)
    except NotEnoughPerms as exc:
        raise http_exception(exc) from exc

    if not enabled:
        await repo.disable()

    full_name = getattr(repo, 'full_name', None) or '{}/{}'.format(
        user.username, name)
    return RedirectResponse('/{}/settings'.format(full_name), status_code=303)


@router.get('/{owner}/{name}/settings')
async def show_settings(request: Request, owner: str, name: str):
    """Shows the settings of one repository."""

    user = session.get_user(request)
    if user is None:
        return _login()

    repo = await _get(user, owner, name)
    form = _form(name, getattr(repo, 'url', '') or '',
                 getattr(repo, 'enabled', False))

    return _render_settings(request, repo, owner, name, form)


@router.post('/{owner}/{name}/settings')
async def do_settings(request: Request, owner: str, name: str):
    """Saves the general settings of one repository.

    The name is not here: a repository is read by it, and the urls of the
    other pages carry it.
    """

    user = session.get_user(request)
    if user is None:
        return _login()

    repo = await _get(user, owner, name)
    form_in = await read_form(request)
    url = form_in.get('url', '').strip()
    enabled = 'enabled' in form_in
    form = _form(name, url, enabled)

    if not url:
        return _render_settings(request, repo, owner, name, form,
                                'The url is required.', status=400)

    try:
        await repo.update(url=url)
        if enabled and not repo.enabled:
            await repo.enable()
        elif not enabled and repo.enabled:
            await repo.disable()
    except NotEnoughPerms as exc:
        raise http_exception(exc) from exc

    return RedirectResponse('/{}/{}/settings'.format(owner, name),
                            status_code=303)


@router.post('/{owner}/{name}/settings/delete')
async def do_delete(request: Request, owner: str, name: str):
    """Removes the repository and everything the master keeps about it."""

    user = session.get_user(request)
    if user is None:
        return _login()

    repo = await _get(user, owner, name)
    try:
        await repo.delete()
    except NotEnoughPerms as exc:
        raise http_exception(exc) from exc

    return RedirectResponse('/', status_code=303)
