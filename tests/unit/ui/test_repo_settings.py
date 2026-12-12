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
from unittest import TestCase
from unittest.mock import AsyncMock, patch

from toxiccommon.exceptions import NotEnoughPerms, RepositoryDoesNotExist
from toxiccommon.interfaces import RepositoryInterface, SlaveInterface
from tests.unit.ui.base import BaseViewTest, login_cookies
from toxicwebui.ui.views import repo_settings

ADD_URL = '/repository/add'
SETTINGS_URL = '/root/tupi/settings'
DELETE_URL = '/root/tupi/settings/delete'
REPO_URL = 'git@example.com:tupi.git'


def make_repo(name='tupi', full_name='root/tupi', url=REPO_URL, enabled=True):
    return SimpleNamespace(id='r1', name=name, full_name=full_name, url=url,
                           enabled=enabled, update=AsyncMock(),
                           enable=AsyncMock(), disable=AsyncMock(),
                           delete=AsyncMock())


def make_slave(name):
    return SimpleNamespace(name=name)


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
        got = AsyncMock(return_value=self.repo) if taken else AsyncMock(
            side_effect=RepositoryDoesNotExist)

        with patch.object(RepositoryInterface, 'add', added), \
                patch.object(RepositoryInterface, 'get', got), \
                patch.object(SlaveInterface, 'list', listed):
            response = self.post(ADD_URL, data,
                                 cookies=cookies or login_cookies())

        self.add = added
        self.slaves = listed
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


class SettingsTest(BaseViewTest):

    def _get(self, repo=None, cookies=None, url=SETTINGS_URL, error=None):
        got = AsyncMock(side_effect=error) if error else AsyncMock(
            return_value=repo or make_repo())

        with patch.object(RepositoryInterface, 'get', got):
            return self.get(url, cookies=cookies or login_cookies())

    def _post(self, data, repo=None, error=None, delete=False):
        repo = repo or make_repo()
        if error:
            repo.update = AsyncMock(side_effect=error)
            repo.delete = AsyncMock(side_effect=error)

        with patch.object(RepositoryInterface, 'get',
                          AsyncMock(return_value=repo)):
            target = DELETE_URL if delete else SETTINGS_URL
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

    def test_the_name_is_read_only(self):
        # a repository is read by its name, and the urls of the other pages
        # carry it
        response = self._get()

        self.assertIn('readonly', response.text)

    def test_a_disabled_repository_says_so(self):
        response = self._get(make_repo(enabled=False))

        self.assertIn('disabled', response.text)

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


class HelpersTest(TestCase):

    def test_the_form_of_a_new_repository_has_no_values(self):
        self.assertEqual({'name': '', 'url': '', 'enabled': True},
                         repo_settings._form())
