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

from toxiccommon.exceptions import NotEnoughPerms, RepositoryDoesNotExist
from toxiccommon.interfaces import (BuilderInterface, BuildSetInterface,
                                    RepositoryInterface)
from tests.unit.ui.base import BaseViewTest, login_cookies
from toxicwebui.ui import i18n, utils
from toxicwebui.ui.views import repo

URL = '/juca/tupi'


def make_repo(name='tupi', full_name='juca/tupi', status='fail',
              enabled=True, url='git@example.com:tupi.git'):
    return SimpleNamespace(id='r1', name=name, full_name=full_name, url=url,
                           enabled=enabled, status=status)


def make_builder(name=None, builder_id='b1'):
    # the name is not in the list the hole answers with ``summary=False``:
    # ``Build.to_dict`` builds the builder from the reference, which only
    # carries the id. See ``BuilderInterface.list`` in the view.
    return SimpleNamespace(id=builder_id, name=name)


def make_build(builder=None, status='fail', number=128, uuid='bd1',
               total_time='0:00:48'):
    return SimpleNamespace(builder=builder or make_builder(), status=status,
                           number=number, uuid=uuid, total_time=total_time)


def make_buildset(buildset_id='bs1', title='Deny openat2 on the shared tmp',
                  branch='main', commit='4d1e9b7aabbcc', status='fail',
                  total_time='0:00:48', started=None, created=None,
                  commit_date=None, builds=None):
    return SimpleNamespace(id=buildset_id, title=title, branch=branch,
                           commit=commit, status=status,
                           total_time=total_time, started=started,
                           created=created, commit_date=commit_date,
                           builds=builds or [])


class RepoTest(BaseViewTest):

    def _fetch(self, repo_obj=None, buildsets=None, cookies=None, url=URL,
               builders=None, error=None):
        get = AsyncMock(return_value=repo_obj or make_repo())
        listed = AsyncMock(return_value=buildsets or [])
        named = AsyncMock(side_effect=error) if error else AsyncMock(
            return_value=builders if builders is not None
            else [make_builder('functional')])

        with patch.object(RepositoryInterface, 'get', get), \
                patch.object(BuildSetInterface, 'list', listed), \
                patch.object(BuilderInterface, 'list', named):
            response = self.get(url, cookies=cookies or login_cookies())

        self.builder_list = named
        return response

    def test_without_cookie(self):
        response = self.get(URL)

        self.assertEqual(303, response.status_code)
        self.assertEqual('/login', response.headers['location'])

    def test_repository_does_not_exist(self):
        with patch.object(RepositoryInterface, 'get',
                          AsyncMock(side_effect=RepositoryDoesNotExist)):
            response = self.get(URL, cookies=login_cookies())

        self.assertEqual(404, response.status_code)
        self.assertIn('Page not found.', response.text)

    def test_not_enough_perms(self):
        with patch.object(RepositoryInterface, 'get',
                          AsyncMock(side_effect=NotEnoughPerms)):
            response = self.get(URL, cookies=login_cookies())

        self.assertEqual(403, response.status_code)
        self.assertIn('You are not allowed to see this page.', response.text)

    def test_the_buildsets_are_of_the_repository(self):
        # summary is what brings the builds of each buildset, and the chips
        # of the row are built from them
        listed = AsyncMock(return_value=[])

        with patch.object(RepositoryInterface, 'get',
                          AsyncMock(return_value=make_repo())), \
                patch.object(BuildSetInterface, 'list', listed):
            self.get(URL, cookies=login_cookies())

        args = listed.call_args[0]
        kwargs = listed.call_args[1]
        self.assertEqual('juca/tupi', args[1])
        self.assertIs(False, kwargs['summary'])

    def test_the_crumb_carries_the_full_name(self):
        # the crumb says owner/name here as well, and this page is where the
        # name leads from the other two
        response = self._fetch(buildsets=[make_buildset()])

        crumb = response.text.split('class="crumb"')[1].split('</nav>')[0]
        self.assertIn('<span class="current">juca/tupi</span>', crumb)

    def test_the_locale_route_is_not_a_repository(self):
        # the two segments of /{owner}/{name} match /locale/{code}, and the
        # locale router is the one that has to answer
        get = AsyncMock(return_value=make_repo())

        with patch.object(RepositoryInterface, 'get', get):
            response = self.get('/locale/pt_BR', cookies=login_cookies())

        self.assertEqual(303, response.status_code)
        self.assertFalse(get.called)

    def test_page_head(self):
        response = self._fetch()

        self.assertIn('tupi', response.text)
        self.assertIn('git@example.com:tupi.git', response.text)
        self.assertIn('href="/juca/tupi/waterfall"', response.text)
        self.assertIn('data-status="fail"', response.text)
        self.assertIn('failing', response.text)

    def test_a_disabled_repository_says_so(self):
        response = self._fetch(make_repo(enabled=False))

        self.assertIn('disabled', response.text)

    def test_one_row_per_buildset(self):
        buildsets = [make_buildset('bs1'), make_buildset('bs2')]

        response = self._fetch(buildsets=buildsets)

        self.assertEqual(2, response.text.count('class="buildset-row"'))
        self.assertLess(response.text.index('data-buildset="bs1"'),
                        response.text.index('data-buildset="bs2"'))

    def test_the_row_of_a_buildset(self):
        response = self._fetch(buildsets=[make_buildset()])

        self.assertIn('data-buildset="bs1"', response.text)
        self.assertIn('data-status="fail"', response.text)
        # the title opens the waterfall at the row of the buildset
        self.assertIn('href="/juca/tupi/waterfall#bs1"', response.text)
        self.assertIn('Deny openat2 on the shared tmp', response.text)
        self.assertIn('main', response.text)

    def test_the_commit_keeps_the_whole_hash_in_the_button(self):
        response = self._fetch(buildsets=[make_buildset()])

        self.assertIn('data-copy="4d1e9b7aabbcc"', response.text)
        self.assertIn('>4d1e9b7a<', response.text)

    def test_the_chip_of_a_build(self):
        # the chip is the way into the page of a build from this list
        build = make_build()
        response = self._fetch(buildsets=[make_buildset(builds=[build])])

        self.assertIn('class="build-chip" href="/juca/tupi/build/bd1"',
                      response.text)
        self.assertIn('data-build="bd1"', response.text)
        self.assertIn('data-status="fail"', response.text)
        # the name of the builder is what a row of buildsets is read by, and
        # the number of the build is in the tooltip
        self.assertIn('build-chip-title">functional<', response.text)
        self.assertIn('title="Build #128 ', response.text)
        self.assertIn('failing', response.text)

    def test_a_buildset_without_builds(self):
        response = self._fetch(buildsets=[make_buildset()])

        self.assertNotIn('class="buildset-builds"', response.text)

    def test_the_name_of_the_builder_is_looked_up_once_for_the_page(self):
        # the payload carries only the id of the builder, so the names come
        # from one lookup for the whole page and not one per build
        builders = [make_builder('build', 'b1'), make_builder('lint', 'b2')]
        buildsets = [
            make_buildset('bs1', builds=[
                make_build(),
                make_build(builder=make_builder(builder_id='b2'),
                           uuid='bd2')]),
            make_buildset('bs2', builds=[make_build()])]

        response = self._fetch(buildsets=buildsets, builders=builders)

        self.assertEqual(1, self.builder_list.call_count)
        self.assertEqual(['b1', 'b2'],
                         self.builder_list.call_args[1]['id__in'])
        self.assertIn('build-chip-title">build<', response.text)
        self.assertIn('build-chip-title">lint<', response.text)

    def test_no_lookup_when_the_buildsets_have_no_build(self):
        self._fetch(buildsets=[make_buildset()])

        self.assertFalse(self.builder_list.called)

    def test_the_names_of_the_payload_skip_the_lookup(self):
        # an event carries the name of the builder, and the page reads it
        # from there when it is there
        build = make_build(builder=make_builder('functional'))

        response = self._fetch(buildsets=[make_buildset(builds=[build])])

        self.assertFalse(self.builder_list.called)
        self.assertIn('build-chip-title">functional<', response.text)

    def test_a_failing_lookup_leaves_the_chip_with_the_number(self):
        # the name is a label: a page without it is still the page
        buildset = make_buildset(builds=[make_build()])

        response = self._fetch(buildsets=[buildset], error=NotEnoughPerms())

        self.assertEqual(200, response.status_code)
        self.assertIn('build-chip-title">Build #128<', response.text)

    def test_a_finished_buildset_shows_its_duration(self):
        response = self._fetch(buildsets=[make_buildset()])

        self.assertIn('class="bs-time">48s', response.text)
        self.assertNotIn('data-since', response.text)

    def test_a_running_buildset_counts_from_its_start(self):
        started = datetime.datetime(2026, 12, 6, 4, 0, 0)
        expected = int(started.replace(
            tzinfo=datetime.timezone.utc).timestamp())

        response = self._fetch(buildsets=[make_buildset(total_time='',
                                                        started=started)])

        self.assertIn('data-since="{}"'.format(expected), response.text)

    def test_the_started_at_is_text(self):
        started = datetime.datetime(2026, 12, 6, 4, 12, 8)

        response = self._fetch(buildsets=[make_buildset(started=started)])

        self.assertIn('2026-12-06 04:12:08', response.text)

    def test_the_rerun_stays_on_the_page(self):
        response = self._fetch(buildsets=[make_buildset()])

        self.assertIn('data-url="/juca/tupi/waterfall/rerun"', response.text)
        self.assertIn('data-branch="main"', response.text)
        self.assertIn('data-named-tree="4d1e9b7aabbcc"', response.text)
        # the rerun answered from here carries the url of the new build, and
        # only the button of the page of a build follows it
        self.assertNotIn('data-open', response.text)

    def test_a_running_build_has_a_cancel_button(self):
        buildset = make_buildset(status='running', total_time='',
                                 builds=[make_build(builder=make_builder(
                                     'functional'), status='running',
                                     total_time='')])

        response = self._fetch(buildsets=[buildset])

        self.assertIn('data-cancel="build"', response.text)
        self.assertIn('data-url="/juca/tupi/build/bd1/cancel"',
                      response.text)
        self.assertIn('data-cancel="buildset"', response.text)
        self.assertIn('data-url="/juca/tupi/buildset/bs1/cancel"',
                      response.text)
        self.assertIn('data-cancel-url="/juca/tupi/buildset/"',
                      response.text)

    def test_a_finished_buildset_has_no_cancel_button(self):
        buildset = make_buildset(builds=[make_build(status='fail')])

        response = self._fetch(buildsets=[buildset])

        self.assertNotIn('data-cancel=', response.text)

    def test_the_urls_the_scripts_read(self):
        response = self._fetch(buildsets=[make_buildset()])

        self.assertIn('data-stream-url="/juca/tupi/stream"', response.text)
        self.assertIn('data-build-url="/juca/tupi/build/"', response.text)
        self.assertIn('data-waterfall-url="/juca/tupi/waterfall"',
                      response.text)

    def test_the_pill_of_the_head_is_marked(self):
        # the script repaints this one when the newest buildset starts or
        # ends, so it needs a node of its own and not the first pill of the
        # page, which is the one of a row
        response = self._fetch(buildsets=[make_buildset()])

        self.assertIn('<span data-repo-status>', response.text)

    def test_a_repository_with_nothing_to_report(self):
        # ``ready`` has no colour, so the head is a plain pill like the card
        # of the repository list
        response = self._fetch(repo_obj=make_repo(status='ready'),
                               buildsets=[make_buildset()])

        self.assertIn('class="pill pill-plain"', response.text)

    def test_the_empty_page(self):
        response = self._fetch()

        self.assertIn('No buildset was found for this repository.',
                      response.text)
        self.assertNotIn('class="buildset-row"', response.text)

    def test_in_portuguese(self):
        cookies = dict(login_cookies(), ui_locale='pt_BR')

        buildset = make_buildset(builds=[make_build()])
        response = self._fetch(buildsets=[buildset], cookies=cookies)

        self.assertIn('Repositórios', response.text)
        self.assertIn('functional', response.text)
        self.assertIn('falhando', response.text)


class HelpersTest(TestCase):

    t = i18n.DEFAULT_TRANSLATOR
    names = {'b1': 'functional'}

    def test_a_build_with_no_colour(self):
        # a build with nothing to report yet keeps the chip plain
        build = make_build(status='ready', uuid='', number=0)

        returned = repo._build(build, self.names, self.t)

        self.assertEqual('', returned['css'])
        self.assertEqual('', returned['uuid'])
        self.assertEqual('', returned['number'])
        self.assertTrue(returned['plain'])

    def test_the_chip_carries_the_builder(self):
        returned = repo._build(make_build(), self.names, self.t)

        self.assertEqual('functional', returned['chip'])
        self.assertEqual('functional', returned['builder'])
        # the number of the build is in the tooltip, not in the chip
        self.assertEqual('Build #128 \u00b7 fail', returned['title'])

    def test_the_name_of_the_payload_wins_over_the_lookup(self):
        build = make_build(builder=make_builder('lint'))

        returned = repo._build(build, self.names, self.t)

        self.assertEqual('lint', returned['chip'])

    def test_a_build_without_a_name_falls_back_to_the_number(self):
        # ``_get_builder_dict`` in the master only sends the name when the
        # builder has one, and a build still has to be called something
        build = make_build(builder=make_builder(builder_id='gone'))

        returned = repo._build(build, self.names, self.t)

        self.assertEqual('', returned['builder'])
        self.assertEqual('Build #128', returned['chip'])

    def test_a_build_without_a_builder(self):
        returned = repo._build(SimpleNamespace(status='fail'), self.names,
                               self.t)

        # no builder and no number, so the tooltip has no build to name
        self.assertEqual('Build \u00b7 fail', returned['title'])
        self.assertEqual('Build', returned['chip'])

    def test_the_running_build(self):
        returned = repo._build(make_build(status='running'), self.names,
                               self.t)

        self.assertTrue(returned['running'])

    def test_the_ids_are_the_ones_the_payload_did_not_name(self):
        buildsets = [make_buildset(builds=[
            make_build(),
            make_build(builder=make_builder('lint', 'b2'), uuid='bd2'),
            make_build(builder=SimpleNamespace(id=''), uuid='bd3')])]

        self.assertEqual(['b1'], repo._builder_ids(buildsets))

    def test_a_buildset_without_a_commit_or_a_created(self):
        buildset = make_buildset(commit='', created=None, started=None,
                                 builds=None)

        returned = repo._buildset(buildset, self.names, self.t)

        self.assertEqual('', returned['commit'])
        self.assertEqual('', returned['commit_full'])
        self.assertEqual('', returned['when'])
        self.assertEqual([], returned['builds'])

    def test_the_label_of_a_buildset_comes_from_created(self):
        created = utils._now() - datetime.timedelta(hours=2)
        buildset = make_buildset(created=created)

        returned = repo._buildset(buildset, self.names, self.t)

        self.assertIn('ago', returned['when'])

    def test_the_label_of_a_buildset_falls_back_to_the_start(self):
        # the hole sends ``created`` as a datetime, and a buildset read from
        # an older document may have a string there
        started = utils._now() - datetime.timedelta(days=2)
        buildset = make_buildset(created='not a date', started=started)

        returned = repo._buildset(buildset, self.names, self.t)

        self.assertIn('ago', returned['when'])

    def test_a_repository_without_a_full_name_or_a_url(self):
        returned = repo._repo(SimpleNamespace(name='tupi'), 'tupi')

        self.assertEqual('tupi', returned['full_name'])
        self.assertEqual('', returned['url'])
        self.assertFalse(returned['enabled'])
        # a repository with no status has nothing to report yet
        self.assertFalse(returned['status']['plain'])
