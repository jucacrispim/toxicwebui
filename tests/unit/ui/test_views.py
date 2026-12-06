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

import datetime
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

from toxiccommon.interfaces import RepositoryInterface, UserInterface
from toxicwebui.ui import session
from toxicwebui.ui.app import create_app
from toxicwebui.ui.config import get_cookie_secret


def make_user():
    return SimpleNamespace(id='5b7a125d0f0f15440f7256dd',
                           email='root@toxicbuild.local', username='root')


def login_cookies():
    user = make_user()
    value = session.encode(session.encode_user(user), get_cookie_secret())
    return {session.COOKIE_NAME: value}


def make_repo(name='tupi', status='success', commit='8f3a2c1aabbccdd',
              title='Fix the symlink escape', total_time=80, started=None):
    """Returns a repository as the hole sends it."""

    buildset = None
    if commit or title or started:
        started = started or datetime.datetime(2026, 12, 6, 11, 0, 0)
        buildset = SimpleNamespace(commit=commit, title=title,
                                   started=started, total_time=total_time)

    return SimpleNamespace(id='1', name=name, enabled=True, status=status,
                           last_buildset=buildset)


class BaseViewTest(TestCase):

    def setUp(self):
        super().setUp()
        self.app = create_app()

    def client(self, cookies=None):
        return TestClient(self.app, follow_redirects=False,
                          cookies=cookies or {})

    def get(self, url, cookies=None):
        return self.client(cookies).get(url)

    def post(self, url, data=None, cookies=None):
        return self.client(cookies).post(url, data=data or {})


class LoginTest(BaseViewTest):

    def test_show_login(self):
        response = self.get('/login')

        self.assertEqual(200, response.status_code)
        self.assertIn('Sign in', response.text)

    def test_show_login_with_error(self):
        response = self.get('/login?error=1')

        self.assertIn('Invalid username or password.', response.text)

    def test_show_login_when_logged(self):
        response = self.get('/login', cookies=login_cookies())

        self.assertEqual(303, response.status_code)
        self.assertEqual('/', response.headers['location'])

    def test_do_login(self):
        user = make_user()
        data = {'username_or_email': 'root', 'password': 'toxicroot'}

        with patch.object(UserInterface, 'authenticate',
                          AsyncMock(return_value=user)) as authenticate:
            response = self.post('/login', data=data)

        authenticate.assert_awaited_once_with('root', 'toxicroot')
        self.assertEqual(303, response.status_code)
        self.assertEqual('/', response.headers['location'])
        self.assertIn(session.COOKIE_NAME, response.headers['set-cookie'])

    def test_do_login_without_credentials(self):
        with patch.object(UserInterface, 'authenticate',
                          AsyncMock(side_effect=Exception('nope'))):
            response = self.post('/login', data={})

        self.assertEqual(303, response.status_code)
        self.assertEqual('/login?error=1', response.headers['location'])

    def test_do_logout(self):
        response = self.get('/logout', cookies=login_cookies())

        self.assertEqual(303, response.status_code)
        self.assertEqual('/login', response.headers['location'])
        self.assertIn('expires', response.headers['set-cookie'])


class ReposTest(BaseViewTest):

    def _list(self, repos):
        return patch.object(RepositoryInterface, 'list',
                            AsyncMock(return_value=repos))

    def test_without_cookie(self):
        response = self.get('/')

        self.assertEqual(303, response.status_code)
        self.assertEqual('/login', response.headers['location'])

    def test_list(self):
        repo = make_repo()

        with self._list([repo]):
            response = self.get('/', cookies=login_cookies())

        self.assertEqual(200, response.status_code)
        self.assertIn('tupi', response.text)
        self.assertIn('passing', response.text)
        self.assertIn('8f3a2c1', response.text)
        self.assertIn('buildset finished', response.text)
        self.assertIn('1 enabled', response.text)

    def test_list_in_portuguese(self):
        cookies = dict(login_cookies(), ui_locale='pt_BR')

        with self._list([make_repo()]):
            response = self.get('/', cookies=cookies)

        self.assertEqual(200, response.status_code)
        self.assertIn('<html lang="pt-BR">', response.text)
        self.assertIn('Seus repositórios', response.text)
        self.assertIn('passando', response.text)
        self.assertIn('buildset finalizado', response.text)
        self.assertIn('buildset finalizado há', response.text)
        self.assertIn('1 habilitado', response.text)

    def test_list_summary_with_failing_and_running(self):
        repos = [make_repo('tupi', 'fail'), make_repo('caged', 'running')]

        with self._list(repos):
            response = self.get('/', cookies=login_cookies())

        self.assertIn('2 enabled', response.text)
        self.assertIn('1 failing', response.text)
        self.assertIn('1 running', response.text)

    def test_list_without_builds(self):
        repo = make_repo(status='ready', commit='', title='')

        with self._list([repo]):
            response = self.get('/', cookies=login_cookies())

        self.assertIn('no builds', response.text)
        self.assertIn('No buildset was found for this repository.',
                      response.text)

    def test_list_with_buildset_running(self):
        repo = make_repo(total_time=None)

        with self._list([repo]):
            response = self.get('/', cookies=login_cookies())

        self.assertIn('buildset started', response.text)

    def test_list_empty(self):
        with self._list([]):
            response = self.get('/', cookies=login_cookies())

        self.assertEqual(200, response.status_code)
        self.assertIn('No repository yet.', response.text)
        self.assertIn('0 enabled', response.text)


class LocaleTest(BaseViewTest):

    def test_set_locale(self):
        response = self.get('/locale/pt_BR?next=/repos')

        self.assertEqual(303, response.status_code)
        self.assertEqual('/repos', response.headers['location'])
        self.assertIn('ui_locale=pt_BR', response.headers['set-cookie'])

    def test_set_locale_without_next(self):
        response = self.get('/locale/pt_BR')

        self.assertEqual('/', response.headers['location'])

    def test_next_cannot_leave_the_host(self):
        for url in ('/locale/pt_BR?next=//evil.com',
                    '/locale/pt_BR?next=http://evil.com'):
            response = self.get(url)

            self.assertEqual('/', response.headers['location'])

    def test_unknown_locale(self):
        response = self.get('/locale/xx_XX')

        self.assertEqual(404, response.status_code)


class StaticTest(BaseViewTest):

    def test_css(self):
        response = self.get('/static/style.css')

        self.assertEqual(200, response.status_code)
        self.assertIn('data-status', response.text)
