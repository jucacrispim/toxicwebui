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

from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from toxiccommon.exceptions import NotEnoughPerms, RepositoryDoesNotExist
from toxiccommon.interfaces import SlaveInterface
from toxiccore.exceptions import ToxicClientException
from tests.unit.ui.base import BaseViewTest, login_cookies
from toxicwebui.ui.views import utils

MANAGE_URL = '/settings/slaves'
ADD_URL = '/slave/add'
NAME_URL = '/slave/name-available'
SETTINGS_URL = '/slave/root/local'
DELETE_URL = '{}/delete'.format(SETTINGS_URL)
JSON = {'Accept': 'application/json'}


def make_slave(name='local', host='localhost', port=7777, is_alive=False,
               on_demand=False, full_name=None, instance_confs=None):
    return SimpleNamespace(
        id='s-{}'.format(name), name=name,
        full_name='root/{}'.format(name) if full_name is None else full_name,
        host=host, port=port, token='8f2c1a90', is_alive=is_alive,
        on_demand=on_demand, use_ssl=True, validate_cert=False,
        instance_confs=instance_confs or {},
        update=AsyncMock(), delete=AsyncMock())


class ManageSlavesTest(BaseViewTest):

    def _get(self, slaves, cookies=None):
        listed = AsyncMock(return_value=slaves)
        with patch.object(SlaveInterface, 'list', listed):
            response = self.get(MANAGE_URL,
                                cookies=cookies or login_cookies())

        self.listed = listed
        return response

    def test_without_cookie(self):
        response = self.get(MANAGE_URL)

        self.assertEqual(303, response.status_code)
        self.assertEqual('/login', response.headers['location'])

    def test_the_locale_route_still_wins(self):
        response = self.get('/locale/pt_BR', cookies=login_cookies())

        self.assertEqual(303, response.status_code)
        self.assertNotEqual(response.headers['location'], MANAGE_URL)

    def test_lists_the_slaves_of_the_account(self):
        response = self._get([make_slave('local'),
                              make_slave('staging', host='10.0.0.12')])

        self.assertEqual(200, response.status_code)
        self.assertIn('>local</a>', response.text)
        self.assertIn('>staging</a>', response.text)
        self.assertIn('localhost:7777', response.text)
        self.assertIn('href="/slave/root/local"', response.text)

    def test_the_pill_of_a_slave_that_answers(self):
        response = self._get([make_slave(is_alive=True)])

        self.assertIn('data-status="success"', response.text)
        self.assertIn('ready', response.text)

    def test_the_pill_of_a_slave_on_demand(self):
        response = self._get([make_slave(on_demand=True)])

        self.assertIn('data-status="pending"', response.text)
        self.assertIn('on demand', response.text)

    def test_the_pill_of_a_slave_that_is_down(self):
        response = self._get([make_slave(is_alive=False, on_demand=False)])

        self.assertIn('offline', response.text)

    def test_the_counts_of_the_head(self):
        response = self._get([make_slave('local', is_alive=True),
                              make_slave('ec2', on_demand=True),
                              make_slave('other')])

        self.assertIn('3 slaves', response.text)
        self.assertIn('1 ready', response.text)
        self.assertIn('1 on demand', response.text)
        self.assertIn('1 offline', response.text)

    def test_the_address_without_a_port_is_the_host(self):
        response = self._get([make_slave(host='localhost', port=None)])

        self.assertIn('localhost</span>', response.text)

    def test_a_slave_without_a_host_has_no_address(self):
        response = self._get([make_slave(host='', port=7777)])

        self.assertEqual(200, response.status_code)
        self.assertIn('slave-table-addr"></span>', response.text)

    def test_a_slave_without_a_name_still_has_a_row(self):
        # the hole may send a slave without the full name, and the row falls
        # back to the name it has
        response = self._get([make_slave('local', full_name='')])

        self.assertIn('href="/slave/local"', response.text)

    def test_the_filter_the_page_uses(self):
        response = self._get([make_slave('local')])

        self.assertIn('data-list-filter', response.text)
        self.assertIn('data-list-row', response.text)
        self.assertIn('data-name="local"', response.text)

    def test_the_tabs_point_at_both_management_pages(self):
        response = self._get([])

        self.assertIn('/settings/repositories"', response.text)
        self.assertIn('/settings/slaves"', response.text)

    def test_no_slave_is_a_page_and_not_an_error(self):
        response = self._get([])

        self.assertEqual(200, response.status_code)
        self.assertIn('You have no slaves yet.', response.text)


class NameAvailableTest(BaseViewTest):

    def _get(self, name, slaves=None, cookies=None):
        with patch.object(SlaveInterface, 'list',
                          AsyncMock(return_value=slaves or [])):
            return self.get('{}?name={}'.format(NAME_URL, name),
                            cookies=login_cookies() if cookies is None
                            else cookies)

    def test_without_cookie(self):
        response = self.get(NAME_URL)

        self.assertEqual(401, response.status_code)

    def test_an_empty_name_is_a_400(self):
        response = self._get('')

        self.assertEqual(400, response.status_code)

    def test_a_free_name(self):
        response = self._get('new-slave', [make_slave('local')])

        self.assertEqual({'available': True}, response.json())

    def test_a_name_the_account_already_has(self):
        response = self._get('local', [make_slave('local')])

        self.assertEqual({'available': False}, response.json())


class AddTest(BaseViewTest):

    form = {'name': 'local', 'host': 'localhost', 'port': '7777',
            'token': '8f2c1a90', 'use_ssl': 'on'}

    def _post(self, data, slaves=None, added=None, error=None,
              cookies=None):
        added = added or make_slave()
        add = AsyncMock(return_value=added)
        if error:
            add = AsyncMock(side_effect=error)

        with patch.object(SlaveInterface, 'add', add), \
                patch.object(SlaveInterface, 'list',
                             AsyncMock(return_value=slaves or [])):
            response = self.post(ADD_URL, data,
                                 cookies=cookies or login_cookies())

        self.add = add
        return response

    def test_without_cookie(self):
        response = self.get(ADD_URL)

        self.assertEqual(303, response.status_code)
        self.assertEqual('/login', response.headers['location'])

    def test_without_cookie_asks_for_json(self):
        response = self.client({}).get(ADD_URL, headers=JSON)

        self.assertEqual(401, response.status_code)

    def test_post_without_cookie(self):
        response = self.post(ADD_URL, self.form)

        self.assertEqual(303, response.status_code)
        self.assertEqual('/login', response.headers['location'])

    def test_the_form(self):
        response = self.get(ADD_URL, cookies=login_cookies())

        self.assertEqual(200, response.status_code)
        self.assertIn('action="/slave/add"', response.text)
        self.assertIn('id="slave-name"', response.text)
        self.assertIn('id="slave-host"', response.text)
        self.assertIn('id="slave-port"', response.text)
        self.assertIn('id="slave-token"', response.text)
        self.assertIn('name="use_ssl"', response.text)
        self.assertIn('name="validate_cert"', response.text)
        self.assertIn('name="on_demand"', response.text)
        self.assertIn('name="instance_id"', response.text)
        self.assertIn('name="region"', response.text)
        self.assertIn('Add slave', response.text)

    def test_the_form_checks_the_name_while_the_reader_types(self):
        response = self.get(ADD_URL, cookies=login_cookies())

        self.assertIn('data-name-url="/slave/name-available"', response.text)
        self.assertIn('data-name-hint', response.text)
        self.assertIn('data-required="name port token"', response.text)

    def test_the_button_of_an_empty_form_comes_disabled(self):
        response = self.get(ADD_URL, cookies=login_cookies())

        self.assertIn('type="submit" disabled>', response.text)

    def test_adds_the_slave_and_goes_to_its_settings(self):
        response = self._post(self.form)

        self.assertEqual(303, response.status_code)
        self.assertEqual('/slave/root/local', response.headers['location'])
        called = self.add.call_args
        self.assertEqual('local', called[0][1])
        self.assertEqual('localhost', called[1]['host'])
        self.assertEqual(7777, called[1]['port'])
        self.assertEqual('8f2c1a90', called[1]['token'])
        self.assertEqual(True, called[1]['use_ssl'])
        self.assertEqual(False, called[1]['validate_cert'])

    def test_the_answer_without_a_full_name_uses_the_owner(self):
        response = self._post(self.form,
                              added=make_slave(full_name=''))

        self.assertEqual('/slave/root/local', response.headers['location'])

    def test_an_on_demand_slave_sends_the_instance_config(self):
        data = dict(self.form, on_demand='on', host='',
                    instance_id='i-0a3f8c9d2b1e', region='us-east-1')

        response = self._post(data)

        self.assertEqual(303, response.status_code)
        called = self.add.call_args[1]
        self.assertEqual(True, called['on_demand'])
        self.assertEqual('ec2', called['instance_type'])
        self.assertEqual({'instance_id': 'i-0a3f8c9d2b1e',
                          'region': 'us-east-1'}, called['instance_confs'])

    def test_a_slave_without_a_name_and_a_token_is_a_400(self):
        response = self._post({'host': 'localhost', 'port': '7777'})

        self.assertEqual(400, response.status_code)
        self.assertIn('The name and the token are required.', response.text)
        self.assertFalse(self.add.called)

    def test_a_port_that_is_not_a_number_is_a_400(self):
        response = self._post(dict(self.form, port='abc'))

        self.assertEqual(400, response.status_code)
        self.assertIn('The port must be a number between 1 and 65535.',
                      response.text)

    def test_a_port_out_of_range_is_a_400(self):
        response = self._post(dict(self.form, port='70000'))

        self.assertEqual(400, response.status_code)
        self.assertFalse(self.add.called)

    def test_an_on_demand_slave_without_the_instance_is_a_400(self):
        data = dict(self.form, on_demand='on', host='')

        response = self._post(data)

        self.assertEqual(400, response.status_code)
        self.assertIn('The instance id and the region are required',
                      response.text)
        self.assertFalse(self.add.called)

    def test_a_slave_without_a_host_is_a_400(self):
        response = self._post(dict(self.form, host=''))

        self.assertEqual(400, response.status_code)
        self.assertIn('The host is required.', response.text)

    def test_a_name_the_account_already_has_is_a_400(self):
        response = self._post(self.form, slaves=[make_slave('local')])

        self.assertEqual(400, response.status_code)
        self.assertIn('A slave with this name already exists.', response.text)
        self.assertFalse(self.add.called)

    def test_the_error_keeps_what_the_reader_typed(self):
        response = self._post(dict(self.form, host='', token='typed-token'))

        self.assertIn('value="typed-token"', response.text)

    def test_a_refusal_of_the_hole_is_a_403(self):
        response = self._post(self.form, error=NotEnoughPerms())

        self.assertEqual(403, response.status_code)


class SettingsTest(BaseViewTest):

    form = {'name': 'local', 'host': '10.0.0.12', 'port': '7778',
            'token': '8f2c1a90', 'use_ssl': 'on', 'validate_cert': 'on'}

    def _get(self, slave=None, error=None, url=SETTINGS_URL, cookies=None):
        got = AsyncMock(side_effect=error) if error else AsyncMock(
            return_value=slave or make_slave())

        with patch.object(SlaveInterface, 'get', got):
            response = self.get(url,
                                cookies=login_cookies()
                                if cookies is None else cookies)

        self.got = got
        return response

    def _post(self, url, data, slave=None, error=None, cookies=None):
        slave = slave or make_slave()
        if error:
            for name in ('update', 'delete'):
                setattr(slave, name, AsyncMock(side_effect=error))

        with patch.object(SlaveInterface, 'get',
                          AsyncMock(return_value=slave)):
            response = self.post(url, data,
                                 cookies=login_cookies()
                                 if cookies is None else cookies)

        self.slave = slave
        return response

    def test_without_cookie(self):
        response = self.get(SETTINGS_URL)

        self.assertEqual(303, response.status_code)
        self.assertEqual('/login', response.headers['location'])

    def test_the_hole_is_asked_by_full_name(self):
        # a lookup by the short name is a slave that does not exist: the
        # hole matches the full name
        self._get()

        called = self.got.call_args
        self.assertEqual('root/local', called[1]['slave_name_or_id'])

    def test_the_page_shows_the_slave(self):
        response = self._get(make_slave(host='localhost', port=7777))

        self.assertEqual(200, response.status_code)
        self.assertIn('value="local"', response.text)
        self.assertIn('readonly', response.text)
        self.assertIn('value="localhost"', response.text)
        self.assertIn('value="7777"', response.text)
        self.assertIn('action="/slave/root/local"', response.text)
        self.assertIn('action="{}"'.format(DELETE_URL), response.text)

    def test_the_page_shows_the_instance_config(self):
        slave = make_slave(on_demand=True, host='', instance_confs={
            'instance_id': 'i-0a3f8c9d2b1e', 'region': 'us-east-1'})

        response = self._get(slave)

        self.assertIn('value="i-0a3f8c9d2b1e"', response.text)
        self.assertIn('value="us-east-1"', response.text)
        self.assertIn('name="on_demand" checked', response.text)

    def test_the_instance_config_can_come_as_an_object(self):
        slave = make_slave(
            on_demand=True,
            instance_confs=SimpleNamespace(instance_id='i-1', region=''))

        response = self._get(slave)

        self.assertIn('value="i-1"', response.text)

    def test_a_slave_without_the_fields_still_renders(self):
        slave = SimpleNamespace(id='s1', name='local', full_name='root/local',
                                update=AsyncMock(), delete=AsyncMock())

        response = self._get(slave)

        self.assertEqual(200, response.status_code)
        self.assertIn('offline', response.text)

    def test_a_slave_that_does_not_exist_is_a_404(self):
        response = self._get(error=RepositoryDoesNotExist())

        self.assertEqual(404, response.status_code)

    def test_the_hole_reports_a_missing_slave_as_a_failure(self):
        # only a missing repository has a status of its own in the hole
        response = self._get(error=ToxicClientException())

        self.assertEqual(404, response.status_code)

    def test_a_slave_the_user_cannot_read_is_a_403(self):
        response = self._get(error=NotEnoughPerms())

        self.assertEqual(403, response.status_code)

    def test_a_path_with_another_name_is_a_404(self):
        response = self._get(slave=make_slave('other'))

        self.assertEqual(404, response.status_code)

    def test_saves_the_settings(self):
        response = self._post(SETTINGS_URL, self.form)

        self.assertEqual(303, response.status_code)
        self.assertEqual(SETTINGS_URL, response.headers['location'])
        self.slave.update.assert_awaited_once_with(
            host='10.0.0.12', port=7778, token='8f2c1a90', use_ssl=True,
            validate_cert=True, on_demand=False, instance_type=None,
            instance_confs={})

    def test_a_form_without_a_host_is_a_400(self):
        response = self._post(SETTINGS_URL, dict(self.form, host=''))

        self.assertEqual(400, response.status_code)
        self.assertIn('The host is required.', response.text)
        self.assertFalse(self.slave.update.called)

    def test_a_save_without_cookie(self):
        response = self._post(SETTINGS_URL, self.form, cookies={})

        self.assertEqual(303, response.status_code)
        self.assertEqual('/login', response.headers['location'])

    def test_a_refusal_on_save_is_a_403(self):
        response = self._post(SETTINGS_URL, self.form, error=NotEnoughPerms())

        self.assertEqual(403, response.status_code)

    def test_deletes_the_slave(self):
        response = self._post(DELETE_URL, {})

        self.assertEqual(303, response.status_code)
        self.assertEqual(MANAGE_URL, response.headers['location'])
        self.assertTrue(self.slave.delete.called)

    def test_a_delete_without_cookie(self):
        response = self._post(DELETE_URL, {}, cookies={})

        self.assertEqual(303, response.status_code)
        self.assertEqual('/login', response.headers['location'])

    def test_a_refusal_on_delete_is_a_403(self):
        response = self._post(DELETE_URL, {}, error=NotEnoughPerms())

        self.assertEqual(403, response.status_code)


class AddressTest(BaseViewTest):

    def test_the_address_is_host_and_port(self):
        self.assertEqual('localhost:7777', utils.slave_address(
            make_slave('local')))

    def test_a_slave_without_a_host_has_no_address(self):
        self.assertEqual('', utils.slave_address(
            make_slave('local', host='')))

    def test_a_slave_without_a_port_is_the_host(self):
        self.assertEqual('localhost', utils.slave_address(
            make_slave('local', port=None)))


class FullNameTest(BaseViewTest):

    def test_the_name_of_the_owner_is_the_username_without_the_property(self):
        user = SimpleNamespace(username='root')

        self.assertEqual('root/tupi', utils.full_name(user, 'tupi'))

    def test_the_name_property_wins(self):
        # User.name is a property that returns the username
        user = SimpleNamespace(name='root', username='root')

        self.assertEqual('root/tupi', utils.full_name(user, 'tupi'))
