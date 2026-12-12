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
from toxiccore.exceptions import ToxicClientException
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

# a row of the advanced card that came back empty. The redirect that follows
# carries the key and the page reads the message from here, so what lands in
# the query string is never the text of the page
FORM_ERRORS = {'branch': 'The branch needs a name.',
               'slave': 'The slave needs a name.',
               'key': 'A name is required.',
               'value': 'The value of the secret is required.',
               'parallel': 'The number of builds in parallel is not a number.'}


def _form(name='', url='', enabled=True):
    """Returns the values the general card shows."""

    return {'name': name, 'url': url, 'enabled': bool(enabled)}


def _head(repo, name, full_name):
    """Returns what the head of the settings page needs."""

    return {'name': name,
            'full_name': full_name,
            'url': getattr(repo, 'url', '') or '',
            'enabled': bool(getattr(repo, 'enabled', False))}


def _branches(repo):
    """Returns the branch configs of ``repo``.

    The hole sends them as plain dicts, and an embedded document would show
    up as an object, so both shapes are read here.
    """

    branches = []
    for branch in getattr(repo, 'branches', None) or []:
        if isinstance(branch, dict):
            name = branch.get('name') or ''
            only_latest = branch.get('notify_only_latest')
        else:
            name = getattr(branch, 'name', '') or ''
            only_latest = getattr(branch, 'notify_only_latest', False)

        branches.append({'name': name, 'only_latest': bool(only_latest)})

    return branches


def _envvars(repo):
    """Returns the environment variables of ``repo`` as a list of pairs.

    The card draws one row per variable, so the template gets a list and not
    the dict the hole sends.
    """

    envvars = getattr(repo, 'envvars', None) or {}
    return [{'key': str(key), 'value': value}
            for key, value in sorted(envvars.items())]


def _address(slave):
    """Returns ``host:port`` of a slave, or an empty string."""

    host = getattr(slave, 'host', None)
    port = getattr(slave, 'port', None)

    if not host:
        return ''

    return '{}:{}'.format(host, port) if port else str(host)


def _slaves(repo, account):
    """Returns every slave of the account, marked with the ones of ``repo``.

    A repository with no slave creates no build, so the card shows the whole
    account and not only the slaves it runs on.
    """

    mine = {getattr(slave, 'name', '') for slave in
            getattr(repo, 'slaves', None) or []}

    return [{'name': getattr(slave, 'name', '') or '',
             'address': _address(slave),
             'on': getattr(slave, 'name', '') in mine}
            for slave in account]


async def _secret_keys(repo):
    """Returns the names of the secrets of ``repo``, without the values.

    The secrets server is a service of its own. When it does not answer, the
    page still shows the card and the row that adds one.
    """

    try:
        secrets = await repo.get_secrets()
    except ToxicClientException:
        return []

    return [{'key': str(key)} for key in sorted(secrets or {})]


async def _advanced(user, repo):
    """Returns what the advanced card shows."""

    return {'branches': _branches(repo),
            'parallel_builds': getattr(repo, 'parallel_builds', None) or '',
            'envvars': _envvars(repo),
            'secrets': await _secret_keys(repo),
            'slaves': _slaves(repo, await SlaveInterface.list(user))}


def _form_error(request):
    """Returns the message of a row of the advanced card that failed.

    A button of that card answers with a redirect, so the message travels in
    the query string. Only the keys of :data:`FORM_ERRORS` are read, and the
    page never echoes what the url says.
    """

    return FORM_ERRORS.get(request.query_params.get('error'))


def _render_add(request, form, error=None, status=200):
    """Renders the form that adds a repository."""

    return render(request, 'repo_add.html',
                  {'form': form, 'error': error, 'is_new': True,
                   'action': '/repository/add', 'cancel_url': '/'},
                  status_code=status)


async def _render_settings(request, user, repo, owner, name, form,
                           error=None, advanced_error=None, status=200):
    """Renders the settings of one repository."""

    full_name = '{}/{}'.format(owner, name)
    settings_url = '/{}/settings'.format(full_name)

    return render(request, 'repo_settings.html',
                  {'repo': _head(repo, name, full_name),
                   'form': form,
                   'error': error,
                   'advanced': await _advanced(user, repo),
                   'advanced_error': advanced_error,
                   'is_new': False,
                   'action': settings_url,
                   'settings_url': settings_url,
                   'cancel_url': '/{}'.format(full_name),
                   'delete_url': '{}/delete'.format(settings_url),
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

    return await _render_settings(request, user, repo, owner, name, form,
                                  advanced_error=_form_error(request))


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
        return await _render_settings(request, user, repo, owner, name, form,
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


async def _add_branch(user, repo, form):
    """Adds one branch config to the repository."""

    branch = form.get('branch', '').strip()
    if not branch:
        return 'branch'

    await repo.add_branch(branch, 'notify_only_latest' in form)
    return None


async def _remove_branch(user, repo, form):
    """Removes one branch config from the repository."""

    branch = form.get('branch', '').strip()
    if not branch:
        return 'branch'

    await repo.remove_branch(branch)
    return None


async def _add_slave(user, repo, form):
    """Puts the repository on one more slave of the account."""

    name = form.get('slave', '').strip()
    if not name:
        return 'slave'

    await repo.add_slave(await SlaveInterface.get(user, name=name))
    return None


async def _remove_slave(user, repo, form):
    """Takes the repository out of one slave."""

    name = form.get('slave', '').strip()
    if not name:
        return 'slave'

    await repo.remove_slave(await SlaveInterface.get(user, name=name))
    return None


async def _parallel_builds(user, repo, form):
    """Saves how many buildsets of the same branch run at once."""

    value = form.get('parallel_builds', '').strip()
    if value and not value.isdigit():
        return 'parallel'

    await repo.update(parallel_builds=int(value) if value else None)
    return None


async def _add_envvar(user, repo, form):
    """Adds one environment variable to the builds of the repository."""

    key = form.get('key', '').strip()
    if not key:
        return 'key'

    await repo.add_envvars(**{key: form.get('value', '')})
    return None


async def _remove_envvar(user, repo, form):
    """Removes one environment variable of the repository."""

    key = form.get('key', '').strip()
    if not key:
        return 'key'

    await repo.rm_envvars(**{key: ''})
    return None


async def _add_secret(user, repo, form):
    """Adds or updates one secret of the repository."""

    key = form.get('key', '').strip()
    value = form.get('value', '')

    if not key:
        return 'key'

    if not value:
        return 'value'

    await repo.add_or_update_secret(key, value)
    return None


async def _remove_secret(user, repo, form):
    """Removes one secret of the repository."""

    key = form.get('key', '').strip()
    if not key:
        return 'key'

    await repo.rm_secret(key)
    return None


async def _change(request, owner, name, action):
    """Runs ``action`` over the repository the path names and goes back.

    Every row of the advanced card is a form of its own, so the answer is
    the same page with the row it changed. A row that came back empty says
    why in the query string, which the page reads back through
    :func:`_form_error`.
    """

    user = session.get_user(request)
    if user is None:
        return _login()

    repo = await _get(user, owner, name)
    form = await read_form(request, keep_blank=True)

    try:
        error = await action(user, repo, form)
    except NotEnoughPerms as exc:
        raise http_exception(exc) from exc

    url = '/{}/{}/settings'.format(owner, name)
    if error:
        return RedirectResponse('{}?error={}'.format(url, error),
                                status_code=303)

    return RedirectResponse(url, status_code=303)


@router.post('/{owner}/{name}/settings/branches/add')
async def add_branch(request: Request, owner: str, name: str):
    """Adds a branch configuration to the repository."""

    return await _change(request, owner, name, _add_branch)


@router.post('/{owner}/{name}/settings/branches/remove')
async def remove_branch(request: Request, owner: str, name: str):
    """Removes a branch configuration from the repository."""

    return await _change(request, owner, name, _remove_branch)


@router.post('/{owner}/{name}/settings/slaves/add')
async def add_slave(request: Request, owner: str, name: str):
    """Puts the repository on one more slave."""

    return await _change(request, owner, name, _add_slave)


@router.post('/{owner}/{name}/settings/slaves/remove')
async def remove_slave(request: Request, owner: str, name: str):
    """Takes the repository out of one slave."""

    return await _change(request, owner, name, _remove_slave)


@router.post('/{owner}/{name}/settings/parallel-builds')
async def save_parallel_builds(request: Request, owner: str, name: str):
    """Saves how many buildsets of the same branch run at once."""

    return await _change(request, owner, name, _parallel_builds)


@router.post('/{owner}/{name}/settings/envvars/add')
async def add_envvar(request: Request, owner: str, name: str):
    """Adds an environment variable to the repository."""

    return await _change(request, owner, name, _add_envvar)


@router.post('/{owner}/{name}/settings/envvars/remove')
async def remove_envvar(request: Request, owner: str, name: str):
    """Removes an environment variable of the repository."""

    return await _change(request, owner, name, _remove_envvar)


@router.post('/{owner}/{name}/settings/secrets/add')
async def add_secret(request: Request, owner: str, name: str):
    """Adds or updates a secret of the repository."""

    return await _change(request, owner, name, _add_secret)


@router.post('/{owner}/{name}/settings/secrets/remove')
async def remove_secret(request: Request, owner: str, name: str):
    """Removes a secret of the repository."""

    return await _change(request, owner, name, _remove_secret)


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
