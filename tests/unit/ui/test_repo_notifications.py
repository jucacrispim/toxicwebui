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

from collections import OrderedDict
from contextlib import ExitStack
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import AsyncMock, patch

from toxiccommon.exceptions import NotEnoughPerms, RepositoryDoesNotExist
from toxiccommon.interfaces import NotificationInterface, RepositoryInterface
from toxiccore.exceptions import ToxicClientException
from tests.unit.ui.base import BaseViewTest, login_cookies
from toxicwebui.ui import i18n
from toxicwebui.ui.views import repo_notifications

NOTIF_URL = '/root/tupi/notifications'
SAVE_URL = '{}/slack-notification'.format(NOTIF_URL)
DISABLE_URL = '{}/disable'.format(SAVE_URL)
SETTINGS_URL = '/root/tupi/settings'
JSON = {'Accept': 'application/json'}

T = i18n.translator('en_US')


def make_repo(name='tupi', full_name='root/tupi', enabled=True):
    return SimpleNamespace(id='r1', name=name, full_name=full_name,
                           url='git@example.com:tupi.git', enabled=enabled)


def field(name, pretty_name, required=False, type_='string', value=None):
    schema = {'pretty_name': pretty_name, 'name': name,
              'required': required, 'type': type_}
    if value is not None:
        schema['value'] = value

    return schema


def make_notification(name='slack-notification', pretty_name='Slack',
                      description='Sends messages to a slack channel',
                      enabled=False, fields=None, branches=None,
                      statuses=None, extra=None):
    """Returns a notification as ``NotificationInterface.list`` answers it."""

    attrs = OrderedDict()
    attrs['repository_id'] = field('repository_id', '', True)
    for fname, schema in (fields if fields is not None else
                          {'webhook_url': field(
                              'webhook_url', 'Webhook URL', True, 'url')}
                          ).items():
        attrs[fname] = schema

    attrs['branches'] = {'name': 'branches', 'pretty_name': 'branches',
                         'required': False, 'type': 'list'}
    attrs['statuses'] = {'name': 'statuses', 'pretty_name': 'statuses',
                         'required': False, 'type': 'list'}
    if branches is not None:
        attrs['branches']['value'] = branches
    if statuses is not None:
        attrs['statuses']['value'] = statuses

    attrs['name'] = name
    attrs['pretty_name'] = pretty_name
    attrs['description'] = description
    if enabled:
        attrs['enabled'] = True

    for key, value in (extra or {}).items():
        attrs[key] = value

    # the two attributes the real object carries and the view must skip
    attrs['_BaseInterface__ordered__'] = []
    attrs['requester'] = None
    return SimpleNamespace(**attrs)


class HelpersTest(TestCase):

    def test_count_says_every_when_the_list_is_empty(self):
        self.assertEqual('every branch',
                         repo_notifications._count(T, [], 'branch',
                                                   'branches'))

    def test_count_says_how_many(self):
        self.assertEqual(
            '2 branches',
            repo_notifications._count(T, ['a', 'b'], 'branch', 'branches'))
        self.assertEqual('1 status',
                         repo_notifications._count(T, ['fail'], 'status',
                                                   'statuses'))

    def test_the_sub_of_a_disabled_notification(self):
        self.assertEqual('not configured',
                         repo_notifications._sub(T, False, [], []))

    def test_the_sub_of_an_enabled_notification(self):
        self.assertEqual(
            '2 branches \u00b7 1 status',
            repo_notifications._sub(T, True, ['a', 'b'], ['fail']))

    def test_the_value_of_a_list_field_is_comma_separated(self):
        self.assertEqual('a, b', repo_notifications._value(
            {'value': ['a', 'b']}))

    def test_a_field_without_a_value(self):
        self.assertEqual('', repo_notifications._value({}))
        self.assertEqual('', repo_notifications._value({'value': None}))

    def test_the_value_of_a_plain_field(self):
        self.assertEqual('http://x', repo_notifications._value(
            {'value': 'http://x'}))

    def test_the_fields_of_a_plugin(self):
        notification = make_notification(
            fields={'webhook_url': field('webhook_url', 'Webhook URL', True,
                                         'url', 'http://x')},
            extra={'internal': field('internal', ''),
                   '_private': 'skip me'})

        self.assertEqual(
            [{'name': 'webhook_url', 'label': 'Webhook URL', 'type': 'url',
              'required': True, 'value': 'http://x'}],
            repo_notifications._fields(notification))

    def test_the_configured_values_of_a_list_field(self):
        notification = make_notification(branches=['master'],
                                         statuses=['fail'])

        self.assertEqual(['master'],
                         repo_notifications._list_value(notification,
                                                        'branches'))
        self.assertEqual(['fail'],
                         repo_notifications._list_value(notification,
                                                        'statuses'))

    def test_a_list_field_that_is_not_configured(self):
        notification = make_notification()

        self.assertEqual([],
                         repo_notifications._list_value(notification,
                                                        'branches'))

    def test_a_list_field_with_a_single_string(self):
        notification = make_notification(branches='master')

        self.assertEqual(['master'],
                         repo_notifications._list_value(notification,
                                                        'branches'))

    def test_a_list_field_the_schema_does_not_carry(self):
        self.assertEqual([],
                         repo_notifications._list_value(make_notification(),
                                                        'nope'))

    def test_the_status_picks_offer_every_status_a_notification_gets(self):
        picks = repo_notifications._status_picks([])
        names = [pick['name'] for pick in picks]

        self.assertEqual(list(repo_notifications.STATUSES), names)
        self.assertIn('fail', names)
        self.assertIn('cancelled', names)
        self.assertIn('warning', names)
        self.assertFalse(any(pick['checked'] for pick in picks))

    def test_a_status_that_is_never_notified_is_not_offered(self):
        # a buildset without config or without builds is never started, and
        # preparing and pending are statuses of a build and a step: the
        # notification carries the buildset status, so a pick of those would
        # filter nothing
        names = [pick['name'] for pick in
                 repo_notifications._status_picks([])]

        for status in ('no builds', 'no config', 'preparing', 'pending'):
            self.assertNotIn(status, names)

    def test_the_status_picks_mark_the_chosen_ones(self):
        picks = repo_notifications._status_picks(['fail'])
        checked = [pick['name'] for pick in picks if pick['checked']]

        self.assertEqual(['fail'], checked)

    def test_split_accepts_commas_and_repeated_values(self):
        self.assertEqual(['a', 'b', 'c'],
                         repo_notifications._split([' a , b', 'c,']))

    def test_split_of_nothing(self):
        self.assertEqual([], repo_notifications._split(None))
        self.assertEqual([], repo_notifications._split(['']))

    def test_the_config_of_a_notification(self):
        notification = make_notification(
            fields={'webhook_url': field('webhook_url', 'Webhook URL', True,
                                         'url'),
                    'recipients': field('recipients', 'Recipients', True,
                                        'list')})
        form = {'webhook_url': [' http://x '],
                'recipients': ['a@x, b@x'],
                'branches': ['master, release'],
                'statuses': ['fail', 'success']}

        config, missing = repo_notifications._config(notification, form)

        self.assertIsNone(missing)
        self.assertEqual('http://x', config['webhook_url'])
        self.assertEqual(['a@x', 'b@x'], config['recipients'])
        self.assertEqual(['master', 'release'], config['branches'])
        self.assertEqual(['fail', 'success'], config['statuses'])

    def test_the_config_names_the_first_missing_required_field(self):
        notification = make_notification()
        form = {'webhook_url': [''], 'branches': ['']}

        config, missing = repo_notifications._config(notification, form)

        self.assertEqual('Webhook URL', missing)
        self.assertEqual('', config['webhook_url'])

    def test_find(self):
        slack = make_notification()
        webhook = make_notification(name='custom-webhook',
                                    pretty_name='Custom Webhook')

        self.assertIs(slack,
                      repo_notifications._find([slack, webhook],
                                               'slack-notification'))
        self.assertIsNone(repo_notifications._find([slack], 'nope'))


class PageTest(BaseViewTest):

    def _get(self, notifications=None, cookies=None, error=None, repo=None,
             url=NOTIF_URL):
        listed = AsyncMock(return_value=notifications or [])
        if error:
            listed = AsyncMock(side_effect=error)

        with patch.object(RepositoryInterface, 'get',
                          AsyncMock(return_value=repo or make_repo())), \
                patch.object(NotificationInterface, 'list', listed):
            return self.get(url, cookies=cookies or login_cookies())

    def test_without_cookie(self):
        response = self.get(NOTIF_URL)

        self.assertEqual(303, response.status_code)
        self.assertEqual('/login', response.headers['location'])

    def test_repository_does_not_exist(self):
        with patch.object(RepositoryInterface, 'get',
                          AsyncMock(side_effect=RepositoryDoesNotExist)):
            response = self.get(NOTIF_URL, cookies=login_cookies())

        self.assertEqual(404, response.status_code)
        self.assertIn('Page not found.', response.text)

    def test_not_enough_perms(self):
        with patch.object(RepositoryInterface, 'get',
                          AsyncMock(side_effect=NotEnoughPerms)):
            response = self.get(NOTIF_URL, cookies=login_cookies())

        self.assertEqual(403, response.status_code)

    def test_the_settings_of_another_repository_are_a_404(self):
        response = self._get(repo=make_repo(full_name='root/caged'))

        self.assertEqual(404, response.status_code)

    def test_the_page(self):
        response = self._get([
            make_notification(enabled=True, branches=['master', 'release'],
                              statuses=['fail'],
                              extra={'webhook_url': field(
                                  'webhook_url', 'Webhook URL', True, 'url',
                                  'https://hooks.slack.com/x')}),
            make_notification(name='custom-webhook',
                              pretty_name='Custom Webhook',
                              description='Sends messages to a webhook')])

        self.assertEqual(200, response.status_code)
        self.assertIn('Slack', response.text)
        self.assertIn('Custom Webhook', response.text)
        self.assertIn('https://hooks.slack.com/x', response.text)
        self.assertIn('value="master, release"', response.text)
        # the sub of the enabled one and the empty state of the other
        self.assertIn('2 branches \u00b7 1 status', response.text)
        self.assertIn('not configured', response.text)
        self.assertIn('action="{}"'.format(SAVE_URL), response.text)
        self.assertIn('formaction="{}"'.format(DISABLE_URL), response.text)
        # every status a buildset can have is a pick
        for status in repo_notifications.STATUSES:
            self.assertIn('value="{}"'.format(status), response.text)

    def test_the_enabled_card_opens_and_shows_the_pill(self):
        response = self._get([make_notification(enabled=True)])

        self.assertIn('<details class="notif is-on" open>', response.text)
        self.assertIn('<span data-notif-on>', response.text)
        self.assertIn('<span data-notif-off hidden>', response.text)

    def test_the_disabled_card_stays_closed(self):
        response = self._get([make_notification()])

        self.assertIn('<details class="notif is-off">', response.text)
        self.assertIn('<span data-notif-on hidden>', response.text)
        self.assertIn('<span data-notif-off>', response.text)

    def test_the_save_comes_disabled_while_a_required_field_is_empty(self):
        # the same rule the post uses, rendered by the server so a browser
        # without the script does not offer a save the server would refuse
        response = self._get([make_notification()])

        save = response.text.split('data-notif-save')[1]
        save = save[:save.index('>')]
        self.assertIn('disabled', save)

    def test_the_save_comes_enabled_when_the_required_field_is_filled(self):
        response = self._get([
            make_notification(
                extra={'webhook_url': field('webhook_url', 'Webhook URL',
                                            True, 'url',
                                            'https://hooks.slack.com/x')})])

        save = response.text.split('data-notif-save')[1]
        save = save[:save.index('>')]
        self.assertNotIn('disabled', save)

    def test_a_notifications_server_that_does_not_answer(self):
        response = self._get(error=ToxicClientException)

        self.assertEqual(200, response.status_code)
        self.assertIn('The notifications server did not answer.',
                      response.text)

    def test_a_notifications_server_that_is_not_listening(self):
        response = self._get(error=OSError)

        self.assertEqual(200, response.status_code)
        self.assertIn('The notifications server did not answer.',
                      response.text)

    def test_a_plugin_without_a_pretty_name_shows_its_name(self):
        response = self._get([make_notification(pretty_name='',
                                                description='')])

        self.assertIn('slack-notification', response.text)

    def test_the_page_has_the_general_tab(self):
        response = self._get([])

        self.assertIn('href="{}"'.format(SETTINGS_URL), response.text)
        self.assertIn('General settings', response.text)
        self.assertIn('class="tab is-active"', response.text)

    def test_the_head_is_the_same_group_of_the_settings_page(self):
        # the transition between the two pages keeps the head still and only
        # changes what is below it
        response = self._get([])

        self.assertIn('class="page-head repo-head"', response.text)
        self.assertIn('class="section-stack repo-content"', response.text)
        # the lead is in the content: its text differs between the two
        # pages, and inside the head it wrapped the buttons in one of them
        head = response.text.split('class="page-head repo-head"')[1]
        head = head.split('class="section-stack repo-content"')[0]
        self.assertNotIn('class="lead"', head)
        content = response.text.split('class="section-stack repo-content"')[1]
        self.assertIn('class="lead"', content)

    def test_in_portuguese(self):
        cookies = dict(login_cookies(), ui_locale='pt_BR')

        response = self._get([make_notification(enabled=True)],
                             cookies=cookies)

        self.assertIn('Notificações', response.text)
        self.assertIn('Desabilitar', response.text)
        self.assertIn('Salvar alterações', response.text)


class SaveTest(BaseViewTest):

    def _post(self, url=SAVE_URL, data=None, notifications=None, cookies=None,
              error=None, repo=None):
        notifications = notifications if notifications is not None else [
            make_notification()]
        listed = AsyncMock(return_value=notifications)
        if error == 'list':
            listed = AsyncMock(side_effect=ToxicClientException)

        calls = {}
        for name in ('enable', 'update', 'disable'):
            side = error if error not in (None, 'list') else None
            calls[name] = AsyncMock(side_effect=side)

        with ExitStack() as stack:
            stack.enter_context(patch.object(
                RepositoryInterface, 'get',
                AsyncMock(return_value=repo or make_repo())))
            stack.enter_context(patch.object(
                NotificationInterface, 'list', listed))
            for name, mock in calls.items():
                stack.enter_context(patch.object(
                    NotificationInterface, name, mock))
            response = self.post(url, data or {}, cookies=cookies
                                 or login_cookies())

        return response, calls

    def test_without_cookie(self):
        response = self.post(SAVE_URL, {})

        self.assertEqual(303, response.status_code)
        self.assertEqual('/login', response.headers['location'])

    def test_enabling_a_notification(self):
        response, calls = self._post(data={
            'webhook_url': 'https://hooks.slack.com/x',
            'branches': 'master, release',
            'statuses': ['fail']})

        self.assertEqual(303, response.status_code)
        self.assertEqual(NOTIF_URL, response.headers['location'])
        calls['enable'].assert_called_once_with(
            'r1', 'slack-notification',
            webhook_url='https://hooks.slack.com/x',
            branches=['master', 'release'], statuses=['fail'])
        self.assertFalse(calls['update'].called)

    def test_updating_a_notification_that_is_already_on(self):
        response, calls = self._post(
            data={'webhook_url': 'https://hooks.slack.com/x'},
            notifications=[make_notification(enabled=True)])

        self.assertEqual(303, response.status_code)
        self.assertTrue(calls['update'].called)
        self.assertFalse(calls['enable'].called)

    def test_a_required_field_that_comes_back_empty(self):
        response, calls = self._post(data={'webhook_url': ''})

        self.assertEqual(400, response.status_code)
        self.assertIn('Webhook URL is required.', response.text)
        self.assertFalse(calls['enable'].called)

    def test_the_notifications_server_refuses_the_config(self):
        response, _ = self._post(
            data={'webhook_url': 'x'}, error=ToxicClientException)

        self.assertEqual(502, response.status_code)
        self.assertIn('The notifications server refused the configuration.',
                      response.text)

    def test_the_notifications_server_does_not_answer_on_save(self):
        response, _ = self._post(data={'webhook_url': 'x'}, error='list')

        self.assertEqual(502, response.status_code)
        self.assertIn('The notifications server did not answer.',
                      response.text)

    def test_an_unknown_notification(self):
        response, _ = self._post(url='{}/nope'.format(NOTIF_URL),
                                 data={'webhook_url': 'x'})

        self.assertEqual(404, response.status_code)

    def test_disabling_a_notification(self):
        response, calls = self._post(
            url=DISABLE_URL, notifications=[make_notification(enabled=True)])

        self.assertEqual(303, response.status_code)
        self.assertEqual(NOTIF_URL, response.headers['location'])
        calls['disable'].assert_called_once_with('r1', 'slack-notification')

    def test_a_disable_the_server_does_not_take(self):
        response, _ = self._post(url=DISABLE_URL, error=ToxicClientException)

        self.assertEqual(502, response.status_code)


class JsonTest(BaseViewTest):
    """The same routes answering json to the script of the page."""

    def _post(self, url=SAVE_URL, data=None, notifications=None,
              cookies=None, error=None):
        notifications = notifications if notifications is not None else [
            make_notification()]
        listed = AsyncMock(return_value=notifications)
        if error == 'list':
            listed = AsyncMock(side_effect=OSError)

        side = error if error not in (None, 'list') else None

        with ExitStack() as stack:
            stack.enter_context(patch.object(
                RepositoryInterface, 'get',
                AsyncMock(return_value=make_repo())))
            stack.enter_context(patch.object(
                NotificationInterface, 'list', listed))
            for name in ('enable', 'update', 'disable'):
                stack.enter_context(patch.object(
                    NotificationInterface, name,
                    AsyncMock(side_effect=side)))
            return self.client(cookies if cookies is not None
                               else login_cookies()).post(
                url, data=data or {}, headers=JSON)

    def test_the_save_answers_the_state_and_the_sub(self):
        response = self._post(data={'webhook_url': 'https://x',
                                    'branches': 'master, release',
                                    'statuses': ['fail']})

        self.assertEqual(200, response.status_code)
        self.assertEqual({'enabled': True, 'sub': '2 branches \u00b7 1 status',
                          'label': 'Save changes'}, response.json())

    def test_the_disable_answers_the_empty_state(self):
        response = self._post(url=DISABLE_URL,
                              notifications=[make_notification(enabled=True)])

        self.assertEqual({'enabled': False, 'sub': 'not configured',
                          'label': 'Enable'}, response.json())

    def test_a_missing_field_is_a_400(self):
        response = self._post(data={'webhook_url': ' '})

        self.assertEqual(400, response.status_code)
        self.assertEqual({'error': 'Webhook URL is required.'},
                         response.json())

    def test_the_error_comes_translated(self):
        cookies = dict(login_cookies(), ui_locale='pt_BR')

        response = self._post(data={'webhook_url': ''}, cookies=cookies)

        self.assertEqual('URL do webhook é obrigatório.',
                         response.json()['error'])

    def test_an_unknown_notification_is_a_404(self):
        response = self._post(url='{}/nope'.format(NOTIF_URL),
                              data={'webhook_url': 'x'})

        self.assertEqual(404, response.status_code)
        self.assertEqual({'error': 'There is no such notification.'},
                         response.json())

    def test_a_server_that_does_not_answer_is_a_502(self):
        response = self._post(data={'webhook_url': 'x'}, error='list')

        self.assertEqual(502, response.status_code)
        self.assertEqual({'error': 'The notifications server did not answer.'},
                         response.json())

    def test_a_save_the_server_refuses_is_a_502(self):
        response = self._post(data={'webhook_url': 'x'},
                              error=ToxicClientException)

        self.assertEqual(502, response.status_code)
        self.assertEqual(
            {'error': 'The notifications server refused the configuration.'},
            response.json())

    def test_without_a_session_is_a_401(self):
        response = self._post(data={'webhook_url': 'x'}, cookies={})

        self.assertEqual(401, response.status_code)

    def test_the_form_without_the_header_still_redirects(self):
        with patch.object(RepositoryInterface, 'get',
                          AsyncMock(return_value=make_repo())), \
                patch.object(NotificationInterface, 'list',
                             AsyncMock(return_value=[make_notification()])), \
                patch.object(NotificationInterface, 'enable', AsyncMock()):
            response = self.post(SAVE_URL, {'webhook_url': 'x'},
                                 cookies=login_cookies())

        self.assertEqual(303, response.status_code)
