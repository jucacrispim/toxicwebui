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

from toxiccommon.exceptions import NotEnoughPerms, RepositoryDoesNotExist
from toxiccommon.interfaces import WaterfallInterface
from tests.unit.ui.base import BaseViewTest, login_cookies
from toxicwebui.ui import i18n
from toxicwebui.ui.app import create_app
from toxicwebui.ui.views import waterfall

URL = '/juca/tupi/waterfall'


def make_builder(name='build', builder_id='b1'):
    return SimpleNamespace(id=builder_id, name=name)


def make_build(builder, status='success', total_time='0:01:20'):
    return SimpleNamespace(builder=builder, status=status,
                           total_time=total_time)


def make_buildset(buildset_id='bs1', title='Fix the symlink escape',
                  branch='master', commit='8f3a2c1aabbccdd',
                  total_time='0:04:56', started=None, created=None,
                  builds=None):
    return SimpleNamespace(id=buildset_id, title=title, branch=branch,
                           commit=commit, total_time=total_time,
                           started=started, created=created,
                           builds=builds or [])


def make_waterfall(buildsets=None, builders=None):
    return SimpleNamespace(buildsets=buildsets or [],
                           builders=builders or [])


class WaterfallTest(BaseViewTest):

    def get(self, url=URL, cookies=None):
        return self.client(cookies).get(url)

    def _fetch(self, waterfall, url=URL, cookies=None):
        with patch.object(WaterfallInterface, 'get',
                          AsyncMock(return_value=waterfall)):
            return self.get(url, cookies=cookies or login_cookies())

    def test_without_cookie(self):
        response = self.get()

        self.assertEqual(303, response.status_code)
        self.assertEqual('/login', response.headers['location'])

    def test_repository_does_not_exist(self):
        with patch.object(WaterfallInterface, 'get',
                          AsyncMock(side_effect=RepositoryDoesNotExist)):
            response = self.get(cookies=login_cookies())

        self.assertEqual(404, response.status_code)
        self.assertIn('Page not found.', response.text)

    def test_not_enough_perms(self):
        with patch.object(WaterfallInterface, 'get',
                          AsyncMock(side_effect=NotEnoughPerms)):
            response = self.get(cookies=login_cookies())

        self.assertEqual(403, response.status_code)
        self.assertIn('You are not allowed to see this page.', response.text)

    def test_branch_is_passed_through(self):
        getter = AsyncMock(return_value=make_waterfall())

        with patch.object(WaterfallInterface, 'get', getter):
            self.get(URL + '?branch=fix/symlink', cookies=login_cookies())

        self.assertEqual('fix/symlink', getter.call_args[1]['branch'])

    def test_no_branch(self):
        getter = AsyncMock(return_value=make_waterfall())

        with patch.object(WaterfallInterface, 'get', getter):
            self.get(cookies=login_cookies())

        self.assertIsNone(getter.call_args[1]['branch'])

    def test_page_head(self):
        buildset = make_buildset(
            created=datetime.datetime(2026, 12, 6, 11, 0, 0))
        waterfall = make_waterfall([buildset], [make_builder()])

        response = self._fetch(waterfall)

        self.assertEqual(200, response.status_code)
        self.assertIn('juca/tupi', response.text)
        self.assertIn('last buildset', response.text)
        self.assertIn('ago', response.text)
        self.assertIn('1 buildset', response.text)

    def test_page_head_in_portuguese(self):
        buildset = make_buildset(
            created=datetime.datetime(2026, 12, 6, 11, 0, 0))
        waterfall_data = make_waterfall([buildset], [make_builder()])
        cookies = dict(login_cookies(), ui_locale='pt_BR')

        response = self._fetch(waterfall_data, cookies=cookies)

        self.assertIn('ltimo buildset', response.text)
        self.assertIn('h\u00e1 ', response.text)

    def test_page_head_with_a_started_buildset(self):
        buildset = make_buildset(
            created=None,
            started=datetime.datetime(2026, 12, 6, 11, 0, 0))
        waterfall = make_waterfall([buildset], [make_builder()])

        response = self._fetch(waterfall)

        self.assertIn('last buildset', response.text)

    def test_columns_follow_the_builders(self):
        builders = [make_builder('build', 'b1'), make_builder('lint', 'b2')]
        buildset = make_buildset(builds=[make_build(builders[0])])

        response = self._fetch(make_waterfall([buildset], builders))

        self.assertIn('<th scope="col">build</th>', response.text)
        self.assertIn('<th scope="col">lint</th>', response.text)

    def test_row(self):
        builder = make_builder()
        buildset = make_buildset(builds=[make_build(builder)])

        response = self._fetch(make_waterfall([buildset], [builder]))

        self.assertIn('Fix the symlink escape', response.text)
        self.assertIn('8f3a2c1a', response.text)
        self.assertNotIn('8f3a2c1aabbccdd', response.text)
        self.assertIn('4m 56s', response.text)
        self.assertIn('data-status="success"', response.text)
        self.assertIn('build \u00b7 success \u00b7 1m 20s', response.text)

    def _table(self, response):
        return response.text.split('<tbody>')[1].split('</tbody>')[0]

    def test_builder_without_a_build(self):
        builders = [make_builder('build', 'b1'), make_builder('lint', 'b2')]
        buildset = make_buildset(builds=[make_build(builders[0])])

        response = self._fetch(make_waterfall([buildset], builders))
        table = self._table(response)

        self.assertIn('build \u00b7 success \u00b7 1m 20s', table)
        self.assertEqual(1, table.count('class="square'))
        self.assertEqual(2, table.count('<td>'))

    def test_buildset_without_builds(self):
        passed = make_buildset()

        response = self._fetch(make_waterfall([passed], [make_builder()]))

        self.assertEqual(200, response.status_code)
        self.assertNotIn('class="square', self._table(response))

    def test_pending_and_running_builds(self):
        builders = [make_builder('build', 'b1'), make_builder('lint', 'b2'),
                    make_builder('docs', 'b3')]
        builds = [make_build(builders[0], 'pending', ''),
                  make_build(builders[1], 'running', '0:00:40')]
        buildset = make_buildset(builds=builds)

        response = self._fetch(make_waterfall([buildset], builders))

        self.assertIn('square is-pending', response.text)
        self.assertIn('square is-running', response.text)
        self.assertIn('data-status="running"', response.text)
        self.assertIn('lint \u00b7 running \u00b7 40s', response.text)

    def test_running_buildset_counts_from_started(self):
        started = datetime.datetime.now(datetime.timezone.utc)
        started = started.replace(tzinfo=None) - datetime.timedelta(
            seconds=600)
        buildset = make_buildset(total_time='', started=started)

        response = self._fetch(make_waterfall([buildset], [make_builder()]))

        self.assertIn('10m 0s', response.text)

    def test_buildset_without_a_start(self):
        buildset = make_buildset(total_time='', started=None)

        response = self._fetch(make_waterfall([buildset], [make_builder()]))

        self.assertNotIn('m 0s', response.text)

    def test_empty(self):
        response = self._fetch(make_waterfall())

        self.assertEqual(200, response.status_code)
        self.assertIn('No buildsets yet.', response.text)
        self.assertIn('0 buildsets', response.text)


class ErrorPageTest(TestCase):

    def setUp(self):
        super().setUp()
        self.client = TestClient(create_app(), follow_redirects=False)

    def test_unknown_page(self):
        response = self.client.get('/no/such/page')

        self.assertEqual(404, response.status_code)
        self.assertIn('Page not found.', response.text)
        self.assertIn('<html', response.text)


class HelpersTest(TestCase):

    def test_square_title_without_a_duration(self):
        build = make_build(make_builder(), 'pending', '')

        returned = waterfall._square(build)

        self.assertEqual('build \u00b7 pending', returned['title'])

    def test_square_without_a_status(self):
        build = SimpleNamespace(builder=make_builder(), status=None,
                                total_time=None)

        returned = waterfall._square(build)

        self.assertEqual('build', returned['title'])

    def test_row_without_builds(self):
        buildset = SimpleNamespace(id='bs1', title=None, branch=None,
                                   commit=None, total_time=None, started=None)

        returned = waterfall._row(buildset, [])

        self.assertEqual('', returned['title'])
        self.assertEqual('', returned['branch'])
        self.assertEqual('', returned['commit'])
        self.assertEqual('', returned['duration'])

    def test_last_buildset_without_buildsets(self):
        self.assertIsNone(waterfall._last_buildset([],
                                                   i18n.DEFAULT_TRANSLATOR))

    def test_last_buildset_without_dates(self):
        returned = waterfall._last_buildset([make_buildset()],
                                            i18n.DEFAULT_TRANSLATOR)

        self.assertEqual('', returned['when'])
