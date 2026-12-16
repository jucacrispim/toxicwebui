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
from toxiccommon.interfaces import RepositoryInterface
from tests.unit.ui.base import BaseViewTest, login_cookies
from toxicwebui.ui.views import manage

MANAGE_URL = '/settings/repositories'
ENABLE_URL = '/settings/repositories/root/tupi/enabled'
JSON = {'Accept': 'application/json'}


def make_repo(name='tupi', full_name=None, url=None, enabled=True):
    return SimpleNamespace(
        id='r-{}'.format(name), name=name, full_name=full_name or
        'root/{}'.format(name), url=url or
        'git@example.com:{}.git'.format(name), enabled=enabled,
        enable=AsyncMock(), disable=AsyncMock())


class ManageTest(BaseViewTest):

    def _get(self, repos, cookies=None):
        listed = AsyncMock(return_value=repos)
        with patch.object(RepositoryInterface, 'list', listed):
            response = self.get(MANAGE_URL,
                                cookies=cookies or login_cookies())

        self.listed = listed
        return response

    def test_without_cookie(self):
        response = self.get(MANAGE_URL)

        self.assertEqual(303, response.status_code)
        self.assertEqual('/login', response.headers['location'])

    def test_the_locale_route_still_wins(self):
        # /settings/repositories is two segments and would be a repository
        # of an owner called settings with another router in front of it
        response = self.get('/locale/pt_BR', cookies=login_cookies())

        self.assertEqual(303, response.status_code)
        self.assertNotEqual(response.headers['location'], MANAGE_URL)

    def test_lists_the_disabled_repositories_too(self):
        # the home filters enabled ones out, and here the disabled one is
        # the thing the reader came to turn on
        response = self._get([make_repo('tupi'),
                              make_repo('llm-bridge', enabled=False)])

        self.assertEqual(200, response.status_code)
        self.assertIn('>tupi</a>', response.text)
        self.assertIn('>llm-bridge</a>', response.text)
        # the hole gets the account and no filter of enabled
        self.assertEqual({}, self.listed.call_args[1])
        self.assertEqual(1, len(self.listed.call_args[0]))

    def test_the_counts_of_the_head(self):
        response = self._get([make_repo('tupi'), make_repo('caged'),
                              make_repo('llm-bridge', enabled=False)])

        self.assertIn('data-count-enabled>2</span>', response.text)
        self.assertIn('data-count-disabled>1</span>', response.text)

    def test_the_disabled_row_is_marked(self):
        response = self._get([make_repo('tupi'),
                              make_repo('llm-bridge', enabled=False)])

        self.assertIn('class="repo-row is-disabled"', response.text)
        self.assertIn('class="repo-row"', response.text)

    def test_the_switch_points_at_the_repository(self):
        response = self._get([make_repo('tupi'),
                              make_repo('llm-bridge', enabled=False)])

        self.assertIn('action="{}"'.format(
            '/settings/repositories/root/llm-bridge/enabled'), response.text)
        self.assertIn('name="enabled"', response.text)
        self.assertIn('data-manage-enabled', response.text)

    def test_the_row_links_to_the_repository(self):
        response = self._get([make_repo('tupi')])

        self.assertIn('href="/root/tupi"', response.text)
        self.assertIn('href="/root/tupi/settings"', response.text)

    def test_the_filter_the_page_uses(self):
        response = self._get([make_repo('tupi')])

        self.assertIn('data-repo-filter', response.text)
        self.assertIn('data-repo-card data-name="tupi"', response.text)

    def test_no_repository_is_a_page_and_not_an_error(self):
        response = self._get([])

        self.assertEqual(200, response.status_code)
        self.assertIn('You have no repositories yet.', response.text)

    def test_the_import_menu_without_configured_urls(self):
        settings = SimpleNamespace(GITHUB_IMPORT_URL=None,
                                   GITLAB_IMPORT_URL=None,
                                   BITBUCKET_IMPORT_URL=None)

        with patch.object(manage, 'get_settings', return_value=settings):
            response = self._get([])

        self.assertIn('href="#"', response.text)

    def test_the_import_url_carries_the_signed_user(self):
        settings = SimpleNamespace(
            GITHUB_IMPORT_URL=None,
            GITLAB_IMPORT_URL='https://gitlab.example.com/oauth?state={state}',
            BITBUCKET_IMPORT_URL='https://bitbucket.example.com/oauth')

        with patch.object(manage, 'get_settings', return_value=settings):
            response = self._get([])

        self.assertNotIn('{state}', response.text)
        self.assertIn('https://gitlab.example.com/oauth?state=', response.text)
        self.assertIn('href="https://bitbucket.example.com/oauth"',
                      response.text)


class SetEnabledTest(BaseViewTest):

    def _post(self, repo=None, data=None, cookies=None, error=None):
        repo = repo or make_repo()
        if error:
            for name in ('enable', 'disable'):
                setattr(repo, name, AsyncMock(side_effect=error))

        with patch.object(RepositoryInterface, 'get',
                          AsyncMock(return_value=repo)):
            return self.client(cookies if cookies is not None
                               else login_cookies()).post(
                ENABLE_URL, data=data or {}, headers=JSON)

    def test_without_cookie(self):
        response = self.client({}).post(ENABLE_URL, headers=JSON)

        self.assertEqual(401, response.status_code)
        self.assertEqual({'error': 'Not signed in'}, response.json())

    def test_without_cookie_answers_a_page_to_a_form(self):
        response = self.client({}).post(ENABLE_URL)

        self.assertEqual(303, response.status_code)
        self.assertEqual('/login', response.headers['location'])

    def test_turns_the_repository_off(self):
        repo = make_repo(enabled=True)

        response = self._post(repo=repo)

        self.assertEqual(200, response.status_code)
        self.assertEqual({'enabled': False}, response.json())
        self.assertTrue(repo.disable.called)
        self.assertFalse(repo.enable.called)

    def test_turns_the_repository_on(self):
        repo = make_repo(enabled=False)

        response = self._post(repo=repo, data={'enabled': 'on'})

        self.assertEqual({'enabled': True}, response.json())
        self.assertTrue(repo.enable.called)
        self.assertFalse(repo.disable.called)

    def test_a_repository_already_on_is_not_enabled_again(self):
        repo = make_repo(enabled=True)

        response = self._post(repo=repo, data={'enabled': 'on'})

        self.assertEqual({'enabled': True}, response.json())
        self.assertFalse(repo.enable.called)
        self.assertFalse(repo.disable.called)

    def test_a_form_without_javascript_goes_back_to_the_page(self):
        repo = make_repo(enabled=True)

        with patch.object(RepositoryInterface, 'get',
                          AsyncMock(return_value=repo)):
            response = self.client(login_cookies()).post(ENABLE_URL)

        self.assertEqual(303, response.status_code)
        self.assertEqual(MANAGE_URL, response.headers['location'])

    def test_a_repository_that_does_not_exist_is_a_404(self):
        repo = make_repo(full_name='root/caged')

        response = self._post(repo=repo)

        self.assertEqual(404, response.status_code)

    def test_a_repository_the_user_cannot_read_is_a_403(self):
        with patch.object(RepositoryInterface, 'get',
                          AsyncMock(side_effect=NotEnoughPerms())):
            response = self.client(login_cookies()).post(ENABLE_URL,
                                                         headers=JSON)

        self.assertEqual(403, response.status_code)

    def test_the_hole_refusal_on_the_switch_is_a_403(self):
        response = self._post(error=NotEnoughPerms())

        self.assertEqual(403, response.status_code)

    def test_an_unknown_repository_from_the_hole_is_a_404(self):
        with patch.object(RepositoryInterface, 'get',
                          AsyncMock(side_effect=RepositoryDoesNotExist())):
            response = self.client(login_cookies()).post(ENABLE_URL,
                                                         headers=JSON)

        self.assertEqual(404, response.status_code)
