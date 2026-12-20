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
from toxiccommon.interfaces import (BuildInterface, BuildSetInterface,
                                    RepositoryInterface)
from toxiccore.exceptions import ToxicClientException

from tests.unit.ui.base import BaseViewTest, login_cookies

BUILD_URL = '/juca/tupi/build/bd1/cancel'
BUILDSET_URL = '/juca/tupi/buildset/bs1/cancel'


def make_repo(full_name='juca/tupi'):
    return {'id': '1', 'name': full_name.split('/')[-1],
            'full_name': full_name}


def make_build(status='running', uuid='bd1', repository=None):
    return SimpleNamespace(uuid=uuid, status=status,
                           repository=repository or make_repo())


def make_buildset(builds=None, repository=None):
    return SimpleNamespace(id='bs1', builds=builds or [],
                           repository=repository or make_repo())


def make_repo_obj(cancel_error=None):
    cancel = AsyncMock(side_effect=cancel_error)
    return SimpleNamespace(id='r1', cancel_build=cancel)


class CancelBuildTest(BaseViewTest):

    def _fetch(self, build=None, build_error=None, repo_error=None,
               cancel_error=None, cookies=None, url=BUILD_URL):
        getter = AsyncMock(return_value=build, side_effect=build_error)
        repo = make_repo_obj(cancel_error=cancel_error)
        repo_get = AsyncMock(return_value=repo, side_effect=repo_error)

        with patch.object(BuildInterface, 'get', getter), \
             patch.object(RepositoryInterface, 'get', repo_get):
            response = self.post(url, cookies=cookies or login_cookies())

        self.repo = repo
        return response

    def test_without_cookie(self):
        response = self._fetch(cookies={'other': 'cookie'})

        self.assertEqual(401, response.status_code)
        self.assertEqual('Not signed in', response.json()['detail'])

    def test_not_enough_perms(self):
        response = self._fetch(build_error=NotEnoughPerms())

        self.assertEqual(403, response.status_code)

    def test_build_does_not_exist(self):
        # an unknown uuid and a broken request look the same from here
        response = self._fetch(build_error=ToxicClientException('gone',
                                                                'error'))

        self.assertEqual(404, response.status_code)

    def test_the_build_of_another_repository(self):
        build = make_build(repository=make_repo('juca/caged'))

        response = self._fetch(build)

        self.assertEqual(404, response.status_code)
        self.repo.cancel_build.assert_not_called()

    def test_a_finished_build_is_not_sent_to_the_hole(self):
        # Build.cancel refuses it with ImpossibleCancellation and the hole
        # still answers ok, so the check is here
        response = self._fetch(make_build(status='success'))

        self.assertEqual(200, response.status_code)
        self.assertEqual({'cancelled': 0}, response.json())
        self.repo.cancel_build.assert_not_called()

    def test_a_pending_build_is_cancelled(self):
        response = self._fetch(make_build(status='pending'))

        self.assertEqual(200, response.status_code)
        self.assertEqual({'cancelled': 1}, response.json())
        self.repo.cancel_build.assert_awaited_once_with('bd1')

    def test_a_running_build_is_cancelled(self):
        response = self._fetch(make_build(status='running'))

        self.assertEqual({'cancelled': 1}, response.json())
        self.repo.cancel_build.assert_awaited_once_with('bd1')

    def test_repository_does_not_exist(self):
        response = self._fetch(make_build(),
                               repo_error=RepositoryDoesNotExist())

        self.assertEqual(502, response.status_code)

    def test_repository_not_enough_perms(self):
        response = self._fetch(make_build(), repo_error=NotEnoughPerms())

        self.assertEqual(403, response.status_code)

    def test_the_hole_is_down(self):
        response = self._fetch(make_build(),
                               cancel_error=ToxicClientException('down',
                                                                 'error'))

        self.assertEqual(502, response.status_code)


class CancelBuildsetTest(BaseViewTest):

    def _fetch(self, buildset=None, buildset_error=None, repo_error=None,
               cancel_error=None, cookies=None, url=BUILDSET_URL):
        getter = AsyncMock(return_value=buildset, side_effect=buildset_error)
        repo = make_repo_obj(cancel_error=cancel_error)
        repo_get = AsyncMock(return_value=repo, side_effect=repo_error)

        with patch.object(BuildSetInterface, 'get', getter), \
             patch.object(RepositoryInterface, 'get', repo_get):
            response = self.post(url, cookies=cookies or login_cookies())

        self.repo = repo
        self.repo_get = repo_get
        return response

    def test_without_cookie(self):
        response = self._fetch(cookies={'other': 'cookie'})

        self.assertEqual(401, response.status_code)

    def test_not_enough_perms(self):
        response = self._fetch(buildset_error=NotEnoughPerms())

        self.assertEqual(403, response.status_code)

    def test_buildset_does_not_exist(self):
        response = self._fetch(buildset_error=ToxicClientException('gone',
                                                                   'error'))

        self.assertEqual(404, response.status_code)

    def test_the_buildset_of_another_repository(self):
        buildset = make_buildset([make_build()],
                                 repository=make_repo('juca/caged'))

        response = self._fetch(buildset)

        self.assertEqual(404, response.status_code)
        self.repo.cancel_build.assert_not_called()

    def test_a_finished_buildset_is_not_sent_to_the_hole(self):
        buildset = make_buildset([make_build('success'),
                                  make_build('fail', 'bd2')])

        response = self._fetch(buildset)

        self.assertEqual(200, response.status_code)
        self.assertEqual({'cancelled': 0}, response.json())
        self.repo.cancel_build.assert_not_called()
        self.repo_get.assert_not_called()

    def test_cancels_only_the_pending_and_running_builds(self):
        buildset = make_buildset([make_build('success', 'bd0'),
                                  make_build('pending', 'bd1'),
                                  make_build('running', 'bd2')])

        response = self._fetch(buildset)

        self.assertEqual({'cancelled': 2}, response.json())
        called = sorted(call.args[0]
                        for call in self.repo.cancel_build.await_args_list)
        self.assertEqual(['bd1', 'bd2'], called)

    def test_one_build_that_fails_does_not_stop_the_others(self):
        buildset = make_buildset([make_build('pending', 'bd1'),
                                  make_build('pending', 'bd2')])

        async def cancel(uuid):
            if uuid == 'bd1':
                raise ToxicClientException('down', 'error')

        response = self._fetch(buildset, cancel_error=cancel)

        self.assertEqual({'cancelled': 1}, response.json())

    def test_repository_does_not_exist(self):
        response = self._fetch(make_buildset([make_build()]),
                               repo_error=RepositoryDoesNotExist())

        self.assertEqual(502, response.status_code)

    def test_repository_not_enough_perms(self):
        response = self._fetch(make_buildset([make_build()]),
                               repo_error=NotEnoughPerms())

        self.assertEqual(403, response.status_code)
