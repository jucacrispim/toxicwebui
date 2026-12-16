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

"""Management of the slaves of the account."""

from fastapi import APIRouter, Request
from fastapi.responses import RedirectResponse

from toxiccommon.exceptions import NotEnoughPerms
from toxiccommon.interfaces import SlaveInterface
from toxicwebui.ui import session
from toxicwebui.ui.forms import read_form
from toxicwebui.ui.templating import render
from toxicwebui.ui.views import http_exception
from toxicwebui.ui.views.utils import (MANAGE_SLAVES_URL, add_form_response,
                                       full_name, get_slave, login_response,
                                       name_available_handler, slave_address)

router = APIRouter()

# the same paths the old ui used, so a bookmark still lands here
MANAGE_URL = MANAGE_SLAVES_URL
ADD_URL = '/slave/add'
NAME_URL = '/slave/name-available'

# the only instance type the master knows
INSTANCE_TYPE = 'ec2'


def _status(slave):
    """Returns the pill of a slave.

    The master sends only ``is_alive`` and ``on_demand``. A slave that is
    down and has an instance of its own is on demand; one that is down
    without it is offline.
    """

    if getattr(slave, 'is_alive', False):
        return {'css': 'success', 'icon': 'check', 'label': 'ready'}

    if getattr(slave, 'on_demand', False):
        return {'css': 'pending', 'icon': 'dot', 'label': 'on demand'}

    return {'css': 'pending', 'icon': 'dot', 'label': 'offline'}


def _row(slave, status):
    """Returns what one row of the management page needs."""

    name = getattr(slave, 'name', None) or ''
    full = getattr(slave, 'full_name', None) or name

    return {'name': name,
            'full_name': full,
            'address': slave_address(slave),
            'status': status,
            'settings_url': '/slave/{}'.format(full)}


def _form(name='', host='', port='', token='', use_ssl=True,
          validate_cert=False, on_demand=False, instance_id='', region=''):
    """Returns the values the form of a slave shows."""

    return {'name': name, 'host': host, 'port': str(port or ''),
            'token': token, 'use_ssl': bool(use_ssl),
            'validate_cert': bool(validate_cert),
            'on_demand': bool(on_demand), 'instance_id': instance_id,
            'region': region}


def _conf(confs, key):
    """Returns one field of ``instance_confs``, in the shape it came.

    The hole sends the instance configuration as a plain dict, and an
    embedded document would show up as an object, so both are read here.
    """

    if isinstance(confs, dict):
        return confs.get(key) or ''

    return getattr(confs, key, '') or ''


def _form_from(slave):
    """Returns the values of the form from the slave the hole sent."""

    confs = getattr(slave, 'instance_confs', None) or {}

    return _form(name=getattr(slave, 'name', '') or '',
                 host=getattr(slave, 'host', '') or '',
                 port=getattr(slave, 'port', '') or '',
                 token=getattr(slave, 'token', '') or '',
                 use_ssl=getattr(slave, 'use_ssl', True),
                 validate_cert=getattr(slave, 'validate_cert', False),
                 on_demand=getattr(slave, 'on_demand', False),
                 instance_id=_conf(confs, 'instance_id'),
                 region=_conf(confs, 'region'))


async def _read_form(request):
    """Returns the body of the form of a slave as the form dict."""

    form_in = await read_form(request)

    return _form(name=form_in.get('name', '').strip(),
                 host=form_in.get('host', '').strip(),
                 port=form_in.get('port', '').strip(),
                 token=form_in.get('token', '').strip(),
                 use_ssl='use_ssl' in form_in,
                 validate_cert='validate_cert' in form_in,
                 on_demand='on_demand' in form_in,
                 instance_id=form_in.get('instance_id', '').strip(),
                 region=form_in.get('region', '').strip())


def _error(form):
    """Returns the msgid of what the form is missing, or ``None``.

    The host of an on-demand slave is the dynamic one the master writes,
    so it is not asked for, and the instance configuration is.
    """

    if not form['name'] or not form['token']:
        return 'The name and the token are required.'

    if not form['port'].isdigit() or not 1 <= int(form['port']) <= 65535:
        return 'The port must be a number between 1 and 65535.'

    if form['on_demand']:
        if not form['instance_id'] or not form['region']:
            return ('The instance id and the region are required with on '
                    'demand.')
        return None

    if not form['host']:
        return 'The host is required.'

    return None


def _options(form):
    """Returns the fields of a slave the form sends to the master.

    The name is not here: a slave is read by it, and the url of every other
    page carries it.
    """

    on_demand = form['on_demand']

    return {'host': form['host'],
            'port': int(form['port']),
            'token': form['token'],
            'use_ssl': form['use_ssl'],
            'validate_cert': form['validate_cert'],
            'on_demand': on_demand,
            'instance_type': INSTANCE_TYPE if on_demand else None,
            'instance_confs': ({'instance_id': form['instance_id'],
                                'region': form['region']}
                               if on_demand else {})}


async def _name_is_free(user, name):
    """Tells if the account has no slave called ``name``.

    The name is unique inside an owner, and the hole has no lookup by
    short name: the listing is what says if the full name is taken.
    """

    wanted = full_name(user, name)
    slaves = await SlaveInterface.list(user)
    return not any(getattr(slave, 'full_name', None) == wanted
                   for slave in slaves)


def _render_add(request, form, error=None, status=200):
    """Renders the form that adds a slave."""

    return render(request, 'slave_add.html',
                  {'form': form, 'error': error, 'is_new': True,
                   'action': ADD_URL, 'cancel_url': MANAGE_URL,
                   'manage_url': MANAGE_URL, 'name_url': NAME_URL},
                  status_code=status)


def _render_settings(request, slave, owner, name, form, error=None,
                     status=200):
    """Renders the settings of one slave."""

    full = '{}/{}'.format(owner, name)

    return render(request, 'slave_settings.html',
                  {'slave': {'name': name, 'full_name': full,
                             'address': slave_address(slave),
                             'status': _status(slave)},
                   'form': form, 'error': error, 'is_new': False,
                   'action': '/slave/{}'.format(full),
                   'delete_url': '/slave/{}/delete'.format(full),
                   'cancel_url': MANAGE_URL, 'manage_url': MANAGE_URL},
                  status_code=status)


@router.get(MANAGE_URL)
async def manage_slaves(request: Request):
    """Shows every slave of the account."""

    user = session.get_user(request)
    if user is None:
        return login_response(request)

    slaves = await SlaveInterface.list(user)
    statuses = [_status(slave) for slave in slaves]
    rows = [_row(slave, status) for slave, status in zip(slaves, statuses)]

    return render(request, 'manage_slaves.html',
                  {'slaves': rows, 'total': len(rows),
                   'alive': sum(1 for s in statuses if s['label'] == 'ready'),
                   'on_demand': sum(1 for s in statuses
                                    if s['label'] == 'on demand'),
                   'offline': sum(1 for s in statuses
                                  if s['label'] == 'offline')})


@router.get(ADD_URL)
async def show_add(request: Request):
    """Shows the empty form of a new slave."""

    return add_form_response(
        request, lambda req: _render_add(req, _form()))


# the add form asks this while the reader types, with the check the post
# does: the name is unique inside an owner
router.add_api_route(
    NAME_URL, name_available_handler(_name_is_free), methods=['GET'])


@router.post(ADD_URL)
async def do_add(request: Request):
    """Adds the slave the form asks for."""

    user = session.get_user(request)
    if user is None:
        return login_response(request)

    form = await _read_form(request)
    error = _error(form)

    if not error and not await _name_is_free(user, form['name']):
        error = 'A slave with this name already exists.'

    if error:
        return _render_add(request, form, error, status=400)

    try:
        slave = await SlaveInterface.add(user, form['name'], owner=user,
                                         **_options(form))
    except NotEnoughPerms as exc:
        raise http_exception(exc) from exc

    full = getattr(slave, 'full_name', None) or full_name(user, form['name'])
    return RedirectResponse('/slave/{}'.format(full), status_code=303)


@router.get('/slave/{owner}/{name}')
async def show_settings(request: Request, owner: str, name: str):
    """Shows the settings of one slave."""

    user = session.get_user(request)
    if user is None:
        return login_response(request)

    slave = await get_slave(user, owner, name)

    return _render_settings(request, slave, owner, name, _form_from(slave))


@router.post('/slave/{owner}/{name}')
async def do_settings(request: Request, owner: str, name: str):
    """Saves the settings of one slave."""

    user = session.get_user(request)
    if user is None:
        return login_response(request)

    slave = await get_slave(user, owner, name)
    form = await _read_form(request)
    # the name is not in the form when the slave exists, and a post that
    # carries one is not renaming it: the urls of the other pages read it
    form['name'] = name

    error = _error(form)
    if error:
        return _render_settings(request, slave, owner, name, form, error,
                                status=400)

    try:
        await slave.update(**_options(form))
    except NotEnoughPerms as exc:
        raise http_exception(exc) from exc

    return RedirectResponse('/slave/{}/{}'.format(owner, name),
                            status_code=303)


@router.post('/slave/{owner}/{name}/delete')
async def do_delete(request: Request, owner: str, name: str):
    """Removes the slave from the account."""

    user = session.get_user(request)
    if user is None:
        return login_response(request)

    slave = await get_slave(user, owner, name)
    try:
        await slave.delete()
    except NotEnoughPerms as exc:
        raise http_exception(exc) from exc

    return RedirectResponse(MANAGE_URL, status_code=303)
