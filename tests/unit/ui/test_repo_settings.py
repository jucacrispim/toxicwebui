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

from pathlib import Path
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import AsyncMock, patch

from toxiccommon.exceptions import NotEnoughPerms, RepositoryDoesNotExist
from toxiccommon.interfaces import RepositoryInterface, SlaveInterface
from toxiccore.exceptions import ToxicClientException
from tests.unit.ui.base import BaseViewTest, login_cookies, make_user
from toxicwebui.ui.views import repo_settings

ADD_URL = '/repository/add'
SETTINGS_URL = '/root/tupi/settings'
DELETE_URL = '/root/tupi/settings/delete'
REPO_URL = 'git@example.com:tupi.git'

STATIC_DIR = Path(__file__).parents[3] / 'toxicwebui' / 'ui' / 'static'


def make_repo(name='tupi', full_name='root/tupi', url=REPO_URL, enabled=True,
              branches=None, envvars=None, parallel_builds=None, slaves=None,
              secrets=None):
    return SimpleNamespace(
        id='r1', name=name, full_name=full_name, url=url, enabled=enabled,
        branches=branches or [], envvars=envvars or {},
        parallel_builds=parallel_builds, slaves=slaves or [],
        get_secrets=AsyncMock(return_value=secrets or {}),
        update=AsyncMock(), enable=AsyncMock(), disable=AsyncMock(),
        delete=AsyncMock(), add_branch=AsyncMock(),
        remove_branch=AsyncMock(), add_slave=AsyncMock(),
        remove_slave=AsyncMock(), add_envvars=AsyncMock(),
        rm_envvars=AsyncMock(), add_or_update_secret=AsyncMock(),
        rm_secret=AsyncMock())


def make_slave(name, host='localhost', port=7777):
    return SimpleNamespace(name=name, host=host, port=port)


class AddTest(BaseViewTest):

    def _post(self, data, repo=None, slaves=None, taken=False,
              error=None, cookies=None):
        """Posts the add form with the hole patched.

        ``taken`` is a repository already answering to the name, and
        ``error`` is what the add itself raises.
        """

        self.repo = repo or make_repo()
        added = AsyncMock(return_value=self.repo)
        if error:
            added = AsyncMock(side_effect=error)

        listed = AsyncMock(return_value=slaves or [])
        by_name = AsyncMock(return_value=[self.repo] if taken else [])

        with patch.object(RepositoryInterface, 'add', added), \
                patch.object(RepositoryInterface, 'list', by_name), \
                patch.object(SlaveInterface, 'list', listed):
            response = self.post(ADD_URL, data,
                                 cookies=cookies or login_cookies())

        self.add = added
        self.slaves = listed
        self.by_name = by_name
        return response

    def test_without_cookie(self):
        response = self.get(ADD_URL)

        self.assertEqual(303, response.status_code)
        self.assertEqual('/login', response.headers['location'])

    def test_post_without_cookie(self):
        response = self.post(ADD_URL, {'name': 'tupi', 'url': REPO_URL})

        self.assertEqual(303, response.status_code)
        self.assertEqual('/login', response.headers['location'])

    def test_the_form(self):
        response = self.get(ADD_URL, cookies=login_cookies())

        self.assertEqual(200, response.status_code)
        self.assertIn('action="/repository/add"', response.text)
        self.assertIn('id="repo-name"', response.text)
        self.assertIn('id="repo-url"', response.text)
        self.assertIn('name="enabled" checked', response.text)
        self.assertIn('Add repository', response.text)
        # the cancel of the add page goes back to the list of repositories
        self.assertIn('class="btn" href="/"', response.text)

    def test_the_form_checks_the_name_while_the_reader_types(self):
        # the master has no unique index on the name, so the answer of this
        # route is the only warning the reader gets before the submit
        response = self.get(ADD_URL, cookies=login_cookies())

        self.assertIn('data-name-url="/repository/name-available"',
                      response.text)
        self.assertIn('data-name-hint', response.text)

    def test_the_button_is_disabled_while_the_form_is_empty(self):
        # the form checks the fields as the reader types, and this is the
        # same answer before the script loads
        response = self.get(ADD_URL, cookies=login_cookies())

        self.assertIn('data-add-form', response.text)
        self.assertIn('disabled',
                      self._submit_button(response.text))

    def test_the_button_is_ready_when_the_form_comes_back_filled(self):
        # a post that failed answers the page with what the reader typed,
        # and the button of a filled form is a button
        response = self._post({'name': 'tupi', 'url': REPO_URL}, taken=True)

        self.assertEqual(400, response.status_code)
        self.assertNotIn('disabled',
                         self._submit_button(response.text))

    def _submit_button(self, text):
        """Returns the markup of the button of the add form."""

        form = text.split('data-add-form')[1]
        return form.split('type="submit"')[1].split('>')[0]

    def test_the_crumb_of_the_add_page(self):
        response = self.get(ADD_URL, cookies=login_cookies())

        crumb = response.text.split('class="crumb"')[1].split('</nav>')[0]
        self.assertIn('>Repositories</a>', crumb)
        self.assertIn('<span class="current">Add repository</span>', crumb)

    def test_the_new_repository_gets_every_slave_of_the_account(self):
        # a repository with no slave creates no build, so the form does not
        # ask for one: the account already answered this question
        response = self._post(
            {'name': 'tupi', 'url': REPO_URL, 'enabled': 'on'},
            slaves=[make_slave('local'), make_slave('staging')])

        self.assertEqual(303, response.status_code)
        self.assertEqual('/root/tupi/settings', response.headers['location'])
        args = self.add.call_args[0]
        # the requester is the owner: the account is the one that adds
        self.assertEqual(args[0], args[3])
        self.assertEqual('root', args[3].username)
        self.assertEqual('tupi', args[1])
        self.assertEqual(REPO_URL, args[2])
        self.assertEqual('git', args[4])
        self.assertEqual(10, self.add.call_args[1]['update_seconds'])
        self.assertEqual(['local', 'staging'],
                         self.add.call_args[1]['slaves'])
        # the box was checked, so nothing else is asked of the repository
        self.assertFalse(self.repo.disable.called)

    def test_a_repository_added_disabled_is_disabled_after_the_add(self):
        # ``Repository`` is created enabled, so an unchecked box is a
        # disable and not a smaller set of fields
        response = self._post({'name': 'tupi', 'url': REPO_URL})

        self.assertEqual(303, response.status_code)
        self.assertTrue(self.repo.disable.called)

    def test_the_name_is_checked_before_the_add(self):
        response = self._post({'name': 'tupi', 'url': REPO_URL}, taken=True)

        self.assertEqual(400, response.status_code)
        self.assertIn('A repository with this name already exists.',
                      response.text)
        self.assertFalse(self.add.called)

    def test_the_name_is_checked_with_the_full_name_of_the_owner(self):
        # the name is unique inside an owner, not in the master: userA/bla
        # and userB/bla are two repositories
        self._post({'name': 'tupi', 'url': REPO_URL, 'enabled': 'on'})

        self.assertEqual({'full_name': 'root/tupi'},
                         self.by_name.call_args[1])
        # a bare name is not a field of the hole, and asking for one is a
        # crash there instead of a filter
        self.assertNotIn('name', self.by_name.call_args[1])

    def test_the_repository_of_another_owner_is_not_a_conflict(self):
        # the listing answers only what the owner has, so a name used by
        # another owner comes back empty
        response = self._post({'name': 'tupi', 'url': REPO_URL,
                               'enabled': 'on'})

        self.assertEqual(303, response.status_code)
        self.assertTrue(self.add.called)

    def test_a_missing_name_keeps_what_the_reader_typed(self):
        response = self._post({'url': REPO_URL, 'enabled': 'on'})

        self.assertEqual(400, response.status_code)
        self.assertIn('The name and the url are required.', response.text)
        self.assertIn('value="{}"'.format(REPO_URL), response.text)
        self.assertFalse(self.slaves.called)

    def test_a_missing_url(self):
        response = self._post({'name': 'tupi'})

        self.assertEqual(400, response.status_code)
        self.assertIn('The name and the url are required.', response.text)
        self.assertIn('value="tupi"', response.text)

    def test_the_values_are_stripped(self):
        self._post({'name': '  tupi  ', 'url': '  ' + REPO_URL + '  ',
                    'enabled': 'on'})

        self.assertEqual('tupi', self.add.call_args[0][1])
        self.assertEqual(REPO_URL, self.add.call_args[0][2])

    def test_not_enough_perms(self):
        response = self._post({'name': 'tupi', 'url': REPO_URL},
                              error=NotEnoughPerms())

        self.assertEqual(403, response.status_code)
        self.assertIn('You are not allowed to see this page.', response.text)

    def test_the_page_knows_where_to_go_without_a_full_name(self):
        # the hole answers the new repository with its full name, and the
        # redirect still has a url when it does not
        repo = SimpleNamespace(disable=AsyncMock())

        response = self._post({'name': 'tupi', 'url': REPO_URL,
                               'enabled': 'on'}, repo=repo)

        self.assertEqual('/root/tupi/settings', response.headers['location'])


class NameAvailableTest(BaseViewTest):
    """The answer the add form asks for while the reader types."""

    URL = '/repository/name-available'

    def _ask(self, name, taken=False, cookies=None):
        listed = AsyncMock(return_value=[make_repo()] if taken else [])

        with patch.object(RepositoryInterface, 'list', listed):
            response = self.get('{}?name={}'.format(self.URL, name),
                                cookies=(cookies if cookies is not None
                                         else login_cookies()))

        self.listed = listed
        return response

    def test_a_free_name(self):
        response = self._ask('caged')

        self.assertEqual(200, response.status_code)
        self.assertEqual({'available': True}, response.json())
        # the same check the post does: the name is unique inside an owner
        self.assertEqual({'full_name': 'root/caged'},
                         self.listed.call_args[1])

    def test_a_taken_name(self):
        response = self._ask('tupi', taken=True)

        self.assertEqual({'available': False}, response.json())

    def test_the_name_is_stripped(self):
        self._ask('%20tupi%20')

        self.assertEqual({'full_name': 'root/tupi'},
                         self.listed.call_args[1])

    def test_an_empty_name_is_not_a_question(self):
        # nothing to ask the master, and no repository is called nothing
        response = self._ask('')

        self.assertEqual(400, response.status_code)
        self.assertFalse(self.listed.called)

    def test_without_a_session(self):
        response = self._ask('tupi', cookies={})

        self.assertEqual(401, response.status_code)
        self.assertFalse(self.listed.called)


class SettingsTest(BaseViewTest):

    slaves = [make_slave('local'), make_slave('staging', host='10.0.0.12')]

    def _get(self, repo=None, cookies=None, url=SETTINGS_URL, error=None,
             slaves=None):
        """Fetches the settings page with the hole and the slaves patched."""

        repo = repo or make_repo()
        got = AsyncMock(side_effect=error) if error else AsyncMock(
            return_value=repo)

        with patch.object(RepositoryInterface, 'get', got), \
                patch.object(SlaveInterface, 'list',
                             AsyncMock(return_value=slaves or [])):
            response = self.get(url, cookies=cookies or login_cookies())

        self.repo = repo
        return response

    def _post(self, data, repo=None, error=None, delete=False,
              action=None, slaves=None):
        """Posts one of the forms of the page.

        ``action`` is the path after the settings url, and ``error`` is what
        the repository raises for the call the form makes.
        """

        repo = repo or make_repo()
        if error:
            for name in ('update', 'delete', 'add_branch', 'remove_branch',
                         'add_slave', 'remove_slave', 'add_envvars',
                         'rm_envvars', 'add_or_update_secret', 'rm_secret'):
                setattr(repo, name, AsyncMock(side_effect=error))

        with patch.object(RepositoryInterface, 'get',
                          AsyncMock(return_value=repo)), \
                patch.object(SlaveInterface, 'get',
                             AsyncMock(return_value=make_slave('local'))), \
                patch.object(SlaveInterface, 'list',
                             AsyncMock(return_value=slaves or [])):
            target = DELETE_URL if delete else SETTINGS_URL
            if action:
                target = '{}/{}'.format(target, action)
            response = self.post(target, data, cookies=login_cookies())

        return response, repo

    def test_without_cookie(self):
        response = self.get(SETTINGS_URL)

        self.assertEqual(303, response.status_code)
        self.assertEqual('/login', response.headers['location'])

    def test_post_without_cookie(self):
        response = self.post(SETTINGS_URL, {'url': REPO_URL})

        self.assertEqual(303, response.status_code)
        self.assertEqual('/login', response.headers['location'])

    def test_repository_does_not_exist(self):
        response = self._get(error=RepositoryDoesNotExist())

        self.assertEqual(404, response.status_code)
        self.assertIn('Page not found.', response.text)

    def test_not_enough_perms(self):
        response = self._get(error=NotEnoughPerms())

        self.assertEqual(403, response.status_code)

    def test_the_settings_of_another_repository_are_a_404(self):
        # the page is of the repository the crumb names, and a link to
        # another one would show tupi settings under caged heading
        response = self._get(make_repo(full_name='root/caged'))

        self.assertEqual(404, response.status_code)

    def test_the_page(self):
        response = self._get()

        self.assertEqual(200, response.status_code)
        self.assertIn('value="tupi"', response.text)
        self.assertIn('value="{}"'.format(REPO_URL), response.text)
        self.assertIn('action="{}"'.format(SETTINGS_URL), response.text)
        self.assertIn('action="{}"'.format(DELETE_URL), response.text)
        self.assertIn('href="/root/tupi"', response.text)
        self.assertIn('href="/root/tupi/waterfall"', response.text)
        self.assertIn('Save changes', response.text)
        self.assertIn('Danger zone', response.text)
        self.assertIn('Delete repository', response.text)
        # the crumb says owner/name and the name of the page, and the name
        # of the repository leads back to its summary
        crumb = response.text.split('class="crumb"')[1].split('</nav>')[0]
        self.assertIn('href="/root/tupi"', crumb)
        self.assertIn('<span class="current">Settings</span>', crumb)

    def test_the_head_is_the_same_group_of_the_notifications_page(self):
        # the transition between the two pages keeps the head still and only
        # changes what is below it
        response = self._get()

        self.assertIn('class="page-head repo-head"', response.text)
        self.assertIn('class="section-stack repo-content"', response.text)
        # the lead is in the content: its text differs between the two
        # pages, and inside the head it wrapped the buttons in one of them
        head = response.text.split('class="page-head repo-head"')[1]
        head = head.split('class="section-stack repo-content"')[0]
        self.assertNotIn('class="lead"', head)
        content = response.text.split('class="section-stack repo-content"')[1]
        self.assertIn('class="lead"', content)

    def test_the_page_has_the_notifications_tab(self):
        # the two pages of a repository are the two tabs, and the tab of the
        # page the reader is on is the one marked
        response = self._get()

        self.assertIn('href="/root/tupi/notifications"', response.text)
        self.assertIn('class="tab is-active"', response.text)

    def test_the_name_is_not_checked_here(self):
        # the name of a repository does not change, so there is nothing to
        # check while the reader types
        response = self._get()

        self.assertNotIn('data-name-url', response.text)
        self.assertNotIn('data-name-hint', response.text)

    def test_the_button_of_the_settings_is_always_a_button(self):
        # the page of a repository that exists has nothing to fill, so the
        # script of the add form does not reach it
        response = self._get()

        self.assertNotIn('data-add-form', response.text)
        self.assertNotIn('type="submit" disabled', response.text)

    def test_the_name_is_read_only(self):
        # a repository is read by its name, and the urls of the other pages
        # carry it
        response = self._get()

        self.assertIn('readonly', response.text)

    def test_a_disabled_repository_says_so(self):
        response = self._get(make_repo(enabled=False))

        self.assertIn('disabled', response.text)

    def test_the_head_hides_the_disabled_label_when_the_repository_is_on(self):
        # the switch repaints this label, so it needs a node of its own
        response = self._get()

        self.assertIn('<span data-disabled-label hidden>', response.text)

    def test_the_head_shows_the_disabled_label(self):
        response = self._get(make_repo(enabled=False))

        self.assertIn('<span data-disabled-label>', response.text)
        self.assertNotIn('data-disabled-label hidden', response.text)

    def test_saving_the_url(self):
        response, repo = self._post({'url': 'git@example.com:caged.git',
                                     'enabled': 'on'})

        self.assertEqual(303, response.status_code)
        self.assertEqual(SETTINGS_URL, response.headers['location'])
        repo.update.assert_called_once_with(url='git@example.com:caged.git')
        # the repository was enabled already, so the box asks for nothing
        self.assertFalse(repo.enable.called)
        self.assertFalse(repo.disable.called)

    def test_checking_the_box_enables_the_repository(self):
        response, repo = self._post({'url': REPO_URL, 'enabled': 'on'},
                                    repo=make_repo(enabled=False))

        self.assertTrue(repo.enable.called)
        self.assertFalse(repo.disable.called)

    def test_unchecking_the_box_disables_the_repository(self):
        response, repo = self._post({'url': REPO_URL})

        self.assertTrue(repo.disable.called)
        self.assertFalse(repo.enable.called)

    def test_a_missing_url_does_not_save(self):
        response, repo = self._post({'name': 'tupi'})

        self.assertEqual(400, response.status_code)
        self.assertIn('The url is required.', response.text)
        self.assertFalse(repo.update.called)

    def test_not_enough_perms_on_save(self):
        response, repo = self._post({'url': REPO_URL},
                                    error=NotEnoughPerms())

        self.assertEqual(403, response.status_code)

    def test_delete_without_cookie(self):
        response = self.post(DELETE_URL, {})

        self.assertEqual(303, response.status_code)
        self.assertEqual('/login', response.headers['location'])

    def test_delete(self):
        response, repo = self._post({}, delete=True)

        self.assertEqual(303, response.status_code)
        self.assertEqual('/', response.headers['location'])
        self.assertTrue(repo.delete.called)

    def test_not_enough_perms_on_delete(self):
        response, repo = self._post({}, error=NotEnoughPerms(), delete=True)

        self.assertEqual(403, response.status_code)

    def test_in_portuguese(self):
        cookies = dict(login_cookies(), ui_locale='pt_BR')

        response = self._get(cookies=cookies)

        self.assertIn('Geral', response.text)
        self.assertIn('Zona de perigo', response.text)
        self.assertIn('Salvar alterações', response.text)


class AdvancedCardTest(BaseViewTest):
    """The card whose every row is a form of its own."""

    def _get(self, repo=None, slaves=None):
        with patch.object(RepositoryInterface, 'get',
                          AsyncMock(return_value=repo or make_repo())), \
                patch.object(SlaveInterface, 'list',
                             AsyncMock(return_value=slaves or [])):
            return self.get(SETTINGS_URL, cookies=login_cookies())

    def _post(self, action, data, repo=None, error=None):
        repo = repo or make_repo()
        if error:
            for name in ('add_branch', 'remove_branch', 'add_slave',
                         'remove_slave', 'add_envvars', 'rm_envvars',
                         'add_or_update_secret', 'rm_secret'):
                setattr(repo, name, AsyncMock(side_effect=error))

        with patch.object(RepositoryInterface, 'get',
                          AsyncMock(return_value=repo)), \
                patch.object(SlaveInterface, 'get',
                             AsyncMock(return_value=make_slave('local'))):
            response = self.post('{}/{}'.format(SETTINGS_URL, action), data,
                                 cookies=login_cookies())

        return response, repo

    def test_without_cookie(self):
        response = self.post('{}/branches/add'.format(SETTINGS_URL),
                             {'branch': 'main'})

        self.assertEqual(303, response.status_code)
        self.assertEqual('/login', response.headers['location'])

    def test_repository_does_not_exist(self):
        with patch.object(RepositoryInterface, 'get',
                          AsyncMock(side_effect=RepositoryDoesNotExist)):
            response = self.post('{}/branches/add'.format(SETTINGS_URL),
                                 {'branch': 'main'},
                                 cookies=login_cookies())

        self.assertEqual(404, response.status_code)

    def test_not_enough_perms(self):
        response, _ = self._post('branches/add', {'branch': 'main'},
                                 error=NotEnoughPerms())

        self.assertEqual(403, response.status_code)

    def test_the_card_shows_the_configuration_of_the_repository(self):
        repo = make_repo(
            branches=[{'name': 'master', 'notify_only_latest': True},
                      {'name': 'release', 'notify_only_latest': False}],
            envvars={'GOFLAGS': '-mod=vendor'},
            parallel_builds=2, slaves=[make_slave('local')],
            secrets={'SECRETS_TOKEN': '8f2c1a90'})

        response = self._get(
            repo, slaves=[make_slave('local'), make_slave('staging')])

        self.assertIn('master', response.text)
        self.assertIn('release', response.text)
        # the branch that only builds the latest change says so in the tooltip
        self.assertIn('title="Only most recent changes"', response.text)
        self.assertIn('value="2"', response.text)
        self.assertIn('GOFLAGS', response.text)
        self.assertIn('-mod=vendor', response.text)
        # the secrets come from a service of their own and the card starts
        # closed, so the list has an url and not the keys
        self.assertIn('data-secrets-url="{}/secrets"'.format(SETTINGS_URL),
                      response.text)
        self.assertNotIn('SECRETS_TOKEN', response.text)
        self.assertNotIn('8f2c1a90', response.text)
        # the slave the repository runs on has the remove button, the other
        # one the add button
        self.assertIn('action="{}/slaves/remove"'.format(SETTINGS_URL),
                      response.text)
        self.assertIn('action="{}/slaves/add"'.format(SETTINGS_URL),
                      response.text)

    def test_the_address_of_a_slave(self):
        response = self._get(slaves=[make_slave('local'),
                                     make_slave('far', host='10.0.0.12')])

        self.assertIn('localhost:7777', response.text)
        self.assertIn('10.0.0.12:7777', response.text)

    def test_an_account_without_slaves(self):
        response = self._get()

        self.assertIn('You have no slave yet.', response.text)

    def test_a_repository_without_branches(self):
        response = self._get()

        self.assertIn('No branch configuration.', response.text)

    def test_the_advanced_card_starts_closed(self):
        # it opens on a click, and the caret is what says so
        response = self._get()

        self.assertIn('<details class="card advanced-card">', response.text)
        self.assertIn('advanced-caret', response.text)
        # the body is inside the details, or closing it would close nothing
        card = response.text.split('advanced-card')[1]
        self.assertIn('id="branches-list"', card)

    def test_an_error_of_a_row_opens_the_card(self):
        # without javascript the message comes on the page, and a closed
        # card hides it
        with patch.object(RepositoryInterface, 'get',
                          AsyncMock(return_value=make_repo())), \
                patch.object(SlaveInterface, 'list',
                             AsyncMock(return_value=[])):
            response = self.get('{}?error=branch'.format(SETTINGS_URL),
                                cookies=login_cookies())

        self.assertIn('<details class="card advanced-card" open>',
                      response.text)

    def test_the_secrets_are_not_fetched_when_the_page_renders(self):
        # the secrets server is the slowest call of the page, and the card
        # that shows the secrets starts closed
        repo = make_repo(secrets={'SECRETS_TOKEN': '8f2c1a90'})

        self._get(repo)

        self.assertFalse(repo.get_secrets.called)

    def test_a_secrets_server_that_does_not_answer(self):
        # the card still shows the row that adds a secret
        repo = make_repo()
        repo.get_secrets = AsyncMock(side_effect=ToxicClientException)

        response = self._get(repo)

        self.assertEqual(200, response.status_code)
        self.assertIn('action="{}/secrets/add"'.format(SETTINGS_URL),
                      response.text)

    def test_adding_a_branch(self):
        response, repo = self._post(
            'branches/add', {'branch': ' fix/symlink ',
                             'notify_only_latest': 'on'})

        self.assertEqual(303, response.status_code)
        self.assertEqual(SETTINGS_URL, response.headers['location'])
        repo.add_branch.assert_called_once_with('fix/symlink', True)

    def test_adding_a_branch_without_the_box(self):
        response, repo = self._post('branches/add', {'branch': 'main'})

        repo.add_branch.assert_called_once_with('main', False)

    def test_a_branch_without_a_name(self):
        response, repo = self._post('branches/add', {'branch': ' '})

        self.assertEqual(
            '{}?error=branch'.format(SETTINGS_URL),
            response.headers['location'])
        self.assertFalse(repo.add_branch.called)

    def test_removing_a_branch(self):
        response, repo = self._post('branches/remove', {'branch': 'main'})

        self.assertEqual(303, response.status_code)
        repo.remove_branch.assert_called_once_with('main')

    def test_removing_a_branch_without_a_name(self):
        response, repo = self._post('branches/remove', {})

        self.assertIn('error=branch', response.headers['location'])
        self.assertFalse(repo.remove_branch.called)

    def test_adding_a_slave(self):
        response, repo = self._post('slaves/add', {'slave': 'local'})

        self.assertEqual(303, response.status_code)
        self.assertTrue(repo.add_slave.called)

    def test_the_slave_is_looked_up_by_full_name(self):
        # the hole matches the full name of a slave, so a lookup by the short
        # name is a slave that does not exist
        repo = make_repo()
        got = AsyncMock(return_value=make_slave('local'))

        with patch.object(RepositoryInterface, 'get',
                          AsyncMock(return_value=repo)), \
                patch.object(SlaveInterface, 'get', got):
            response = self.post('{}/slaves/add'.format(SETTINGS_URL),
                                 {'slave': 'local'},
                                 cookies=login_cookies())

        self.assertEqual(303, response.status_code)
        called = got.call_args
        self.assertEqual('root/local', called[1]['slave_name_or_id'])
        self.assertEqual(make_user().id, called[0][0].id)

    def test_adding_a_slave_without_a_name(self):
        response, repo = self._post('slaves/add', {})

        self.assertIn('error=slave', response.headers['location'])
        self.assertFalse(repo.add_slave.called)

    def test_removing_a_slave(self):
        _, repo = self._post('slaves/remove', {'slave': 'local'})

        self.assertTrue(repo.remove_slave.called)

    def test_removing_a_slave_without_a_name(self):
        response, repo = self._post('slaves/remove', {})

        self.assertIn('error=slave', response.headers['location'])
        self.assertFalse(repo.remove_slave.called)

    def test_saving_the_parallel_builds(self):
        response, repo = self._post('parallel-builds',
                                    {'parallel_builds': '3'})

        self.assertEqual(303, response.status_code)
        repo.update.assert_called_once_with(parallel_builds=3)

    def test_an_empty_parallel_builds_is_no_limit(self):
        _, repo = self._post('parallel-builds', {'parallel_builds': ''})

        repo.update.assert_called_once_with(parallel_builds=None)

    def test_the_parallel_builds_are_a_number(self):
        response, repo = self._post('parallel-builds',
                                    {'parallel_builds': 'many'})

        self.assertIn('error=parallel', response.headers['location'])
        self.assertFalse(repo.update.called)

    def test_adding_an_envvar_with_an_empty_value(self):
        # an empty value is a value: ``read_form`` keeps the pair here
        response, repo = self._post('envvars/add',
                                    {'key': 'GOFLAGS', 'value': ''})

        self.assertEqual(303, response.status_code)
        repo.add_envvars.assert_called_once_with(GOFLAGS='')

    def test_adding_an_envvar_without_a_name(self):
        response, repo = self._post('envvars/add', {'key': '', 'value': '1'})

        self.assertIn('error=key', response.headers['location'])
        self.assertFalse(repo.add_envvars.called)

    def test_removing_an_envvar(self):
        _, repo = self._post('envvars/remove', {'key': 'GOFLAGS'})

        repo.rm_envvars.assert_called_once_with(GOFLAGS='')

    def test_removing_an_envvar_without_a_name(self):
        response, repo = self._post('envvars/remove', {})

        self.assertIn('error=key', response.headers['location'])
        self.assertFalse(repo.rm_envvars.called)

    def test_adding_a_secret(self):
        response, repo = self._post('secrets/add',
                                    {'key': 'TOKEN', 'value': '8f2c1a90'})

        self.assertEqual(303, response.status_code)
        repo.add_or_update_secret.assert_called_once_with('TOKEN', '8f2c1a90')

    def test_a_secret_without_a_name(self):
        response, repo = self._post('secrets/add',
                                    {'key': '', 'value': '8f2c1a90'})

        self.assertIn('error=key', response.headers['location'])
        self.assertFalse(repo.add_or_update_secret.called)

    def test_a_secret_without_a_value(self):
        # an empty secret is not a secret, and the page says why
        response, repo = self._post('secrets/add', {'key': 'TOKEN',
                                                    'value': ''})

        self.assertIn('error=value', response.headers['location'])
        self.assertFalse(repo.add_or_update_secret.called)

    def test_removing_a_secret(self):
        _, repo = self._post('secrets/remove', {'key': 'TOKEN'})

        repo.rm_secret.assert_called_once_with('TOKEN')

    def test_removing_a_secret_without_a_name(self):
        response, repo = self._post('secrets/remove', {})

        self.assertIn('error=key', response.headers['location'])
        self.assertFalse(repo.rm_secret.called)

    def test_the_page_says_why_the_row_failed(self):
        with patch.object(RepositoryInterface, 'get',
                          AsyncMock(return_value=make_repo())), \
                patch.object(SlaveInterface, 'list',
                             AsyncMock(return_value=[])):
            response = self.get('{}?error=branch'.format(SETTINGS_URL),
                                cookies=login_cookies())

        self.assertIn('The branch needs a name.', response.text)

    def test_the_page_does_not_echo_the_query_string(self):
        # the message is a table of the view and not text from the url
        with patch.object(RepositoryInterface, 'get',
                          AsyncMock(return_value=make_repo())), \
                patch.object(SlaveInterface, 'list',
                             AsyncMock(return_value=[])):
            response = self.get('{}?error=somethingelse'.format(SETTINGS_URL),
                                cookies=login_cookies())

        self.assertEqual(200, response.status_code)
        self.assertNotIn('somethingelse', response.text)

    def test_in_portuguese(self):
        cookies = dict(login_cookies(), ui_locale='pt_BR')
        repo = make_repo(branches=[{'name': 'main'}])

        with patch.object(RepositoryInterface, 'get',
                          AsyncMock(return_value=repo)), \
                patch.object(SlaveInterface, 'list',
                             AsyncMock(return_value=[])):
            response = self.get(SETTINGS_URL, cookies=cookies)

        self.assertIn('Adicionar branch', response.text)
        self.assertIn('Remover branch', response.text)
        self.assertIn('Variáveis de ambiente', response.text)


JSON = {'Accept': 'application/json'}


class JsonActionsTest(BaseViewTest):
    """The same routes answering json to the script of the page."""

    def _post(self, url, data, repo=None, error=None, cookies=None):
        repo = repo or make_repo()
        if error:
            for name in ('update', 'delete', 'add_branch', 'remove_branch',
                         'add_slave', 'remove_slave', 'add_envvars',
                         'rm_envvars', 'add_or_update_secret', 'rm_secret'):
                setattr(repo, name, AsyncMock(side_effect=error))

        with patch.object(RepositoryInterface, 'get',
                          AsyncMock(return_value=repo)), \
                patch.object(SlaveInterface, 'get',
                             AsyncMock(return_value=make_slave('local'))):
            return self.client(cookies if cookies is not None
                               else login_cookies()).post(
                url, data=data, headers=JSON)

    def test_a_branch_add_answers_the_branch(self):
        response = self._post('{}/branches/add'.format(SETTINGS_URL),
                              {'branch': 'fix/symlink',
                               'notify_only_latest': 'on'})

        self.assertEqual(200, response.status_code)
        self.assertEqual({'branch': {'name': 'fix/symlink',
                                     'only_latest': True}}, response.json())

    def test_a_branch_remove_answers_the_name(self):
        response = self._post('{}/branches/remove'.format(SETTINGS_URL),
                              {'branch': 'main'})

        self.assertEqual({'branch': 'main'}, response.json())

    def test_a_branch_without_a_name_is_a_400(self):
        response = self._post('{}/branches/add'.format(SETTINGS_URL),
                              {'branch': ' '})

        self.assertEqual(400, response.status_code)
        self.assertEqual({'error': 'The branch needs a name.'},
                         response.json())

    def test_the_error_comes_translated(self):
        cookies = dict(login_cookies(), ui_locale='pt_BR')

        response = self._post('{}/branches/add'.format(SETTINGS_URL),
                              {'branch': ''}, cookies=cookies)

        self.assertEqual('O branch precisa de um nome.',
                         response.json()['error'])

    def test_a_slave_add_answers_the_row(self):
        response = self._post('{}/slaves/add'.format(SETTINGS_URL),
                              {'slave': 'local'})

        self.assertEqual({'slave': {'name': 'local',
                                    'address': 'localhost:7777',
                                    'on': True}}, response.json())

    def test_a_slave_remove_answers_the_row(self):
        response = self._post('{}/slaves/remove'.format(SETTINGS_URL),
                              {'slave': 'local'})

        self.assertEqual({'slave': {'name': 'local',
                                    'address': 'localhost:7777',
                                    'on': False}}, response.json())

    def test_the_parallel_builds_answer_the_number(self):
        response = self._post('{}/parallel-builds'.format(SETTINGS_URL),
                              {'parallel_builds': '3'})

        self.assertEqual({'parallel_builds': 3}, response.json())

    def test_an_empty_parallel_builds_answers_no_limit(self):
        response = self._post('{}/parallel-builds'.format(SETTINGS_URL),
                              {'parallel_builds': ''})

        self.assertEqual({'parallel_builds': None}, response.json())

    def test_an_envvar_add_answers_the_pair(self):
        # an empty value is a value, and the row the script builds shows it
        response = self._post('{}/envvars/add'.format(SETTINGS_URL),
                              {'key': 'GOFLAGS', 'value': ''})

        self.assertEqual({'key': 'GOFLAGS', 'value': ''}, response.json())

    def test_an_envvar_remove_answers_the_key(self):
        response = self._post('{}/envvars/remove'.format(SETTINGS_URL),
                              {'key': 'GOFLAGS'})

        self.assertEqual({'key': 'GOFLAGS'}, response.json())

    def test_a_secret_add_answers_the_key_and_not_the_value(self):
        response = self._post('{}/secrets/add'.format(SETTINGS_URL),
                              {'key': 'TOKEN', 'value': '8f2c1a90'})

        self.assertEqual({'key': 'TOKEN'}, response.json())
        self.assertNotIn('8f2c1a90', response.text)

    def test_a_secret_without_a_value_is_a_400(self):
        response = self._post('{}/secrets/add'.format(SETTINGS_URL),
                              {'key': 'TOKEN', 'value': ''})

        self.assertEqual(400, response.status_code)
        self.assertEqual({'error': 'The value of the secret is required.'},
                         response.json())

    def test_a_secret_remove_answers_the_key(self):
        response = self._post('{}/secrets/remove'.format(SETTINGS_URL),
                              {'key': 'TOKEN'})

        self.assertEqual({'key': 'TOKEN'}, response.json())

    def test_the_general_save_answers_the_url(self):
        response = self._post(SETTINGS_URL,
                              {'url': 'git@example.com:caged.git',
                               'enabled': 'on'})

        self.assertEqual(200, response.status_code)
        self.assertEqual({'url': 'git@example.com:caged.git',
                          'enabled': True}, response.json())

    def test_the_general_save_without_a_url_is_a_400(self):
        response = self._post(SETTINGS_URL, {'name': 'tupi'})

        self.assertEqual(400, response.status_code)
        self.assertEqual({'error': 'The url is required.'}, response.json())

    def test_delete_answers_the_url_of_the_list(self):
        response = self._post(DELETE_URL, {})

        self.assertEqual({'url': '/'}, response.json())

    def test_without_a_session_is_a_401(self):
        # the script reads the 401 and sends the browser to the login page
        response = self._post('{}/branches/add'.format(SETTINGS_URL),
                              {'branch': 'main'}, cookies={})

        self.assertEqual(401, response.status_code)

    def test_the_form_without_the_header_still_redirects(self):
        with patch.object(RepositoryInterface, 'get',
                          AsyncMock(return_value=make_repo())), \
                patch.object(SlaveInterface, 'get',
                             AsyncMock(return_value=make_slave('local'))):
            response = self.post('{}/branches/add'.format(SETTINGS_URL),
                                 {'branch': 'main'},
                                 cookies=login_cookies())

        self.assertEqual(303, response.status_code)


class SecretsEndpointTest(BaseViewTest):
    """The list of secrets the advanced card asks for when it opens."""

    URL = '{}/secrets'.format(SETTINGS_URL)

    def _get(self, repo=None, cookies=None):
        repo = repo or make_repo()

        with patch.object(RepositoryInterface, 'get',
                          AsyncMock(return_value=repo)):
            response = self.get(self.URL,
                                cookies=(cookies if cookies is not None
                                         else login_cookies()))

        return response, repo

    def test_the_names_of_the_secrets_without_the_values(self):
        repo = make_repo(secrets={'ZSH': '1', 'SECRETS_TOKEN': '8f2c1a90'})

        response, _ = self._get(repo)

        self.assertEqual(200, response.status_code)
        self.assertEqual({'secrets': [{'key': 'SECRETS_TOKEN'},
                                      {'key': 'ZSH'}]}, response.json())
        self.assertNotIn('8f2c1a90', response.text)

    def test_without_a_session_is_a_401_for_the_script(self):
        response = self.client({}).get(self.URL, headers=JSON)

        self.assertEqual(401, response.status_code)

    def test_repository_does_not_exist(self):
        with patch.object(RepositoryInterface, 'get',
                          AsyncMock(side_effect=RepositoryDoesNotExist)):
            response = self.get(self.URL, cookies=login_cookies())

        self.assertEqual(404, response.status_code)

    def test_not_enough_perms(self):
        with patch.object(RepositoryInterface, 'get',
                          AsyncMock(side_effect=NotEnoughPerms)):
            response = self.get(self.URL, cookies=login_cookies())

        self.assertEqual(403, response.status_code)

    def test_a_secrets_server_that_does_not_answer(self):
        repo = make_repo()
        repo.get_secrets = AsyncMock(side_effect=ToxicClientException)

        response, _ = self._get(repo)

        self.assertEqual(200, response.status_code)
        self.assertEqual({'secrets': []}, response.json())

    def test_a_secrets_server_that_is_not_listening(self):
        repo = make_repo()
        repo.get_secrets = AsyncMock(side_effect=OSError)

        response, _ = self._get(repo)

        self.assertEqual({'secrets': []}, response.json())


class SwitchTest(BaseViewTest):
    """The enabled switch, which saves on its own."""

    URL = '{}/enabled'.format(SETTINGS_URL)

    def _switch(self, repo, on, cookies=None, json=True):
        data = {'enabled': 'on'} if on else {}

        with patch.object(RepositoryInterface, 'get',
                          AsyncMock(return_value=repo)):
            client = self.client(cookies if cookies is not None
                                 else login_cookies())
            if json:
                return client.post(self.URL, data=data, headers=JSON)
            return client.post(self.URL, data=data)

    def test_it_turns_the_repository_on(self):
        repo = make_repo(enabled=False)

        response = self._switch(repo, True)

        self.assertEqual(200, response.status_code)
        self.assertEqual({'enabled': True}, response.json())
        self.assertTrue(repo.enable.called)
        self.assertFalse(repo.disable.called)

    def test_it_turns_the_repository_off(self):
        repo = make_repo(enabled=True)

        response = self._switch(repo, False)

        self.assertEqual({'enabled': False}, response.json())
        self.assertTrue(repo.disable.called)
        self.assertFalse(repo.enable.called)

    def test_it_asks_nothing_of_a_repository_already_in_that_state(self):
        # the switch saves what it shows, and a click on a box that is
        # already in that state is no work for the hole
        repo = make_repo(enabled=True)

        self._switch(repo, True)

        self.assertFalse(repo.enable.called)
        self.assertFalse(repo.disable.called)

    def test_it_does_not_touch_the_url_of_the_card(self):
        # the card also holds the url, and a half typed one would be saved
        # by a click on the switch
        repo = make_repo()

        self._switch(repo, False)

        self.assertFalse(repo.update.called)

    def test_without_a_session_is_a_401(self):
        response = self._switch(make_repo(), True, cookies={})

        self.assertEqual(401, response.status_code)

    def test_without_javascript_it_redirects_to_the_page(self):
        response = self._switch(make_repo(enabled=False), True, json=False)

        self.assertEqual(303, response.status_code)
        self.assertEqual(SETTINGS_URL, response.headers['location'])


class HelpersTest(TestCase):

    def test_the_form_of_a_new_repository_has_no_values(self):
        self.assertEqual({'name': '', 'url': '', 'enabled': True},
                         repo_settings._form())

    def test_a_branch_config_that_is_a_dict(self):
        # the hole sends the branches of the repository as plain dicts
        repo = make_repo(branches=[{'name': 'main',
                                    'notify_only_latest': True}])

        self.assertEqual([{'name': 'main', 'only_latest': True}],
                         repo_settings._branches(repo))

    def test_a_branch_config_that_is_an_object(self):
        branch = SimpleNamespace(name='main', notify_only_latest=False)
        repo = make_repo(branches=[branch])

        self.assertEqual([{'name': 'main', 'only_latest': False}],
                         repo_settings._branches(repo))

    def test_a_repository_without_branches_or_envvars(self):
        repo = SimpleNamespace()

        self.assertEqual([], repo_settings._branches(repo))
        self.assertEqual([], repo_settings._envvars(repo))

    def test_the_envvars_come_in_order(self):
        repo = make_repo(envvars={'ZSH': '1', 'AWS': '2'})

        self.assertEqual([{'key': 'AWS', 'value': '2'},
                          {'key': 'ZSH', 'value': '1'}],
                         repo_settings._envvars(repo))

    def test_the_slaves_of_the_account_marked_with_the_ones_of_the_repo(self):
        repo = make_repo(slaves=[make_slave('local')])

        returned = repo_settings._slaves(repo, [make_slave('local'),
                                                make_slave('staging')])

        self.assertTrue(returned[0]['on'])
        self.assertFalse(returned[1]['on'])

    def test_a_message_for_a_row_that_failed(self):
        request = SimpleNamespace(query_params={'error': 'branch'})

        self.assertEqual('The branch needs a name.',
                         repo_settings._form_error(request))

    def test_no_message_without_a_known_key(self):
        request = SimpleNamespace(query_params={})

        self.assertIsNone(repo_settings._form_error(request))


class LayoutTest(TestCase):

    """The stylesheet is the other half of the card that opens."""

    def setUp(self):
        super().setUp()
        self.css = (STATIC_DIR / 'style.css').read_text()

    def test_a_second_click_does_not_select_the_card(self):
        # two clicks on the head land inside the double click interval, and
        # the default action of that is to select the text: the card opened
        # by the first click came out all selected
        head = self.css.split('.advanced-card > .card-head {')[1].split('}')[0]
        self.assertIn('user-select: none;', head)
        self.assertIn('-webkit-user-select: none;', head)

    def test_the_card_opens_and_closes_with_a_transition(self):
        # a closed details is display none, and no transition reaches that:
        # the row goes from 0fr to 1fr, which interpolates in every engine.
        # block-size auto would need interpolate-size, which firefox does not
        # have, and there the card would open and shut without growing
        self.assertIn('.advanced-card::details-content', self.css)
        self.assertIn('grid-template-rows: 0fr;', self.css)
        self.assertIn('.advanced-card[open]::details-content', self.css)
        self.assertIn('grid-template-rows: 1fr;', self.css)
        self.assertNotIn('interpolate-size', self.css)

    def test_the_card_closes_without_the_height_of_the_padding(self):
        # the body is the item of the row and it is the one with the padding:
        # left alone, the card shuts at the height of it and a strip stays
        body = self.css.split('.advanced-card > .card-body {')[1]
        body = body.split('}')[0]
        self.assertIn('min-height: 0;', body)
        self.assertIn('padding-block: 0;', body)
        opened = '.advanced-card[open] > .card-body { padding-block: 16px; }'
        self.assertIn(opened, self.css)

    def test_the_content_leaves_only_at_the_end_of_the_close(self):
        # without allow-discrete the content disappears at the first frame
        # and the card shuts instead of sliding
        self.assertIn('content-visibility 0.24s allow-discrete', self.css)
