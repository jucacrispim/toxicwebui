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
from pathlib import Path
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

from toxiccommon.exceptions import NotEnoughPerms, RepositoryDoesNotExist
from toxiccommon.interfaces import (BuildSetInterface, RepositoryInterface,
                                    WaterfallInterface)
from toxiccore.exceptions import ToxicClientException

from tests.unit.ui.base import BaseViewTest, login_cookies
from toxicwebui.ui import i18n
from toxicwebui.ui.app import create_app
from toxicwebui.ui.views import waterfall

URL = '/juca/tupi/waterfall'
STATIC_DIR = Path(__file__).parents[3] / 'toxicwebui' / 'ui' / 'static'


def make_builder(name='build', builder_id='b1'):
    return SimpleNamespace(id=builder_id, name=name)


def make_build(builder, status='success', total_time='0:01:20', number=1,
               uuid='bd1', steps=None, started=None):
    return SimpleNamespace(builder=builder, status=status,
                           total_time=total_time, number=number, uuid=uuid,
                           steps=steps or [], started=started)


def make_step(name='Linter checks', status='success', uuid='st1',
              total_time='0:00:12', started=None):
    return SimpleNamespace(name=name, status=status, uuid=uuid,
                           total_time=total_time, started=started)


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

    def test_the_block_of_the_build_keeps_the_italic(self):
        # the catalogue marks the word with <i>, and the block shows it as
        # html, so the italic is what the reader sees
        builder = make_builder()
        buildset = make_buildset(builds=[make_build(builder)])
        cookies = dict(login_cookies(), ui_locale='pt_BR')

        response = self._fetch(make_waterfall([buildset], [builder]),
                               cookies=cookies)

        self.assertIn('<span class="wf-build-title"><i>Build</i> #1',
                      response.text)

    def test_the_labels_of_the_script_are_text(self):
        # the script mounts the block of a new build with textContent, so a
        # tag in TOXIC_I18N was printed in the middle of the title
        builder = make_builder()
        buildset = make_buildset(builds=[make_build(builder)])
        cookies = dict(login_cookies(), ui_locale='pt_BR')

        response = self._fetch(make_waterfall([buildset], [builder]),
                               cookies=cookies)

        labels = response.text.split('window.TOXIC_I18N = ')[1]
        labels = labels.split('};')[0]
        self.assertIn('build: "Build"', labels)
        self.assertNotIn('<i>', labels)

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

    def test_the_head_shows_the_name_without_the_owner(self):
        # the crumb is where the full name belongs, the header of the first
        # column is where the repo answers for the builds
        response = self._fetch(make_waterfall())

        self.assertIn('repo-juca-tupi">tupi</span>', response.text)
        self.assertNotIn('repo-juca-tupi">juca/tupi</span>', response.text)

    def test_the_crumb_links_the_repository(self):
        # the crumb says owner/name in every page, and the name leads to the
        # buildsets of the repository
        response = self._fetch(make_waterfall())

        crumb = response.text.split('class="crumb"')[1].split('</nav>')[0]
        self.assertIn('<a href="/juca/tupi">juca/tupi</a>', crumb)
        self.assertIn('<span class="current">Waterfall</span>', crumb)

    def test_the_name_is_the_header_of_the_first_column(self):
        # the old waterfall puts the repo at the top of the sheet, in the
        # band of the builders, and that band is the table header
        response = self._fetch(make_waterfall([make_buildset()],
                                              [make_builder()]))

        head = response.text.split('<thead>')[1].split('</thead>')[0]
        self.assertIn('class="wf-repo"', head)
        self.assertIn('Buildset', head)

    def test_the_repo_keeps_a_heading_for_a_reader(self):
        # the table header cannot be the heading of the page, and the
        # navigation shim moves the focus to it
        response = self._fetch(make_waterfall())

        self.assertIn('<h1 class="visually-hidden">juca/tupi</h1>',
                      response.text)

    def test_an_empty_page_still_shows_the_name(self):
        # without a table there is no header to carry it
        response = self._fetch(make_waterfall(buildsets=[]))

        self.assertIn('class="wf-repo"', response.text)
        self.assertIn('>tupi</span>', response.text)

    def test_the_summary_button_is_gone(self):
        # the builders sit at the top of the sheet, so the head has no tools
        response = self._fetch(make_waterfall())

        self.assertNotIn('Summary', response.text)
        self.assertNotIn('page-tools', response.text)

    def test_the_sheet_is_trimmed_for_the_waterfall(self):
        response = self._fetch(make_waterfall())

        self.assertIn('class="main waterfall-main"', response.text)

    def test_columns_follow_the_builders(self):
        builders = [make_builder('build', 'b1'), make_builder('lint', 'b2')]
        buildset = make_buildset(builds=[make_build(builders[0])])

        response = self._fetch(make_waterfall([buildset], builders))

        self.assertIn('data-builder="b1"', response.text)
        self.assertIn('data-builder="b2"', response.text)
        # the head of a column is painted with its newest build, and a
        # builder with no build keeps plain text
        self.assertIn('class="builder-chip" data-status="success">build',
                      response.text)
        self.assertIn('class="builder-chip">lint', response.text)

    def test_the_header_takes_the_newest_build(self):
        builder = make_builder()
        newest = make_buildset('bs2', builds=[make_build(builder, 'fail')])
        older = make_buildset('bs1', builds=[make_build(builder)])

        response = self._fetch(make_waterfall([newest, older], [builder]))

        self.assertIn('class="builder-chip" data-status="fail">build',
                      response.text)

    def test_a_header_without_a_build_has_no_colour(self):
        # the table only exists with a row, so the buildset has no builds
        response = self._fetch(make_waterfall([make_buildset()],
                                              [make_builder()]))

        self.assertIn('class="builder-chip">build', response.text)
        self.assertNotIn('builder-chip" data-status', response.text)

    def test_row(self):
        builder = make_builder()
        buildset = make_buildset(builds=[make_build(builder)])

        response = self._fetch(make_waterfall([buildset], [builder]))

        self.assertIn('Fix the symlink escape', response.text)
        # the row shows a short commit, the button carries the whole one
        self.assertIn('>8f3a2c1a<', response.text)
        self.assertIn('data-named-tree="8f3a2c1aabbccdd"', response.text)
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
        self.assertEqual(2, table.count('<td data-builder='))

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

        self.assertIn('data-status="pending"', response.text)
        self.assertIn('square is-running', response.text)
        self.assertIn('data-status="running"', response.text)
        self.assertIn('lint \u00b7 running \u00b7 40s', response.text)
        self.assertNotIn('square is-pending', response.text)

    def test_a_running_build_has_a_cancel_button(self):
        builder = make_builder()
        buildset = make_buildset(builds=[make_build(builder, 'running', '')])

        response = self._fetch(make_waterfall([buildset], [builder]))

        self.assertIn('data-cancel="build"', response.text)
        self.assertIn('data-url="/juca/tupi/build/bd1/cancel"',
                      response.text)
        self.assertIn('data-cancel="buildset"', response.text)
        self.assertIn('data-url="/juca/tupi/buildset/bs1/cancel"',
                      response.text)
        self.assertIn('data-cancel-url="/juca/tupi/buildset/"',
                      response.text)

    def test_a_finished_buildset_has_no_cancel_button(self):
        builder = make_builder()
        buildset = make_buildset(builds=[make_build(builder, 'success')])

        response = self._fetch(make_waterfall([buildset], [builder]))

        self.assertNotIn('data-cancel=', response.text)

    def test_the_build_is_a_block_with_its_number_and_its_status(self):
        builder = make_builder()
        buildset = make_buildset(builds=[make_build(builder)])

        response = self._fetch(make_waterfall([buildset], [builder]))

        self.assertIn('class="wf-blocks"', response.text)
        self.assertIn('data-build="bd1"', response.text)
        self.assertIn('Build #1', response.text)
        self.assertIn('class="wf-build-status">passing', response.text)

    def test_one_block_per_step(self):
        builder = make_builder()
        steps = [make_step('Linter checks', 'success', 'st1'),
                 make_step('Unit tests', 'fail', 'st2')]
        buildset = make_buildset(builds=[make_build(builder, steps=steps)])

        response = self._fetch(make_waterfall([buildset], [builder]))

        self.assertEqual(2, response.text.count('class="wf-step"'))
        self.assertIn('data-step="st1"', response.text)
        self.assertIn('class="wf-step-status">failing', response.text)

    def test_the_step_block_opens_the_step_page(self):
        builder = make_builder()
        steps = [make_step('Linter checks', 'success', 'st1')]
        buildset = make_buildset(builds=[make_build(builder, steps=steps)])

        response = self._fetch(make_waterfall([buildset], [builder]))

        self.assertIn('class="wf-step"', response.text)
        self.assertIn(
            'href="/juca/tupi/build/bd1/step/st1"', response.text)

    def test_the_step_block_shows_its_duration(self):
        builder = make_builder()
        steps = [make_step('Linter checks', 'success', 'st1', '0:01:20')]
        buildset = make_buildset(builds=[make_build(builder, steps=steps)])

        response = self._fetch(make_waterfall([buildset], [builder]))

        self.assertIn('class="wf-step-time">1m 20s', response.text)

    def test_a_running_step_has_no_duration_yet(self):
        # total_time is empty until the step ends, and an empty span would
        # leave a gap between the name and the status
        builder = make_builder()
        steps = [make_step('Linter checks', 'running', 'st1', '')]
        buildset = make_buildset(builds=[make_build(builder, steps=steps)])

        response = self._fetch(make_waterfall([buildset], [builder]))

        self.assertNotIn('wf-step-time', response.text)

    def test_the_build_block_shows_its_duration(self):
        builder = make_builder()
        buildset = make_buildset(builds=[make_build(builder,
                                                    total_time='0:01:20')])

        response = self._fetch(make_waterfall([buildset], [builder]))

        self.assertIn('class="wf-build-time">1m 20s', response.text)

    def test_a_running_build_has_no_duration_yet(self):
        builder = make_builder()
        buildset = make_buildset(builds=[make_build(builder, 'running', '')])

        response = self._fetch(make_waterfall([buildset], [builder]))

        self.assertNotIn('wf-build-time', response.text)

    def test_a_running_build_carries_its_start(self):
        started = datetime.datetime(2026, 12, 6, 11, 0, 0)
        expected = int(started.replace(
            tzinfo=datetime.timezone.utc).timestamp())
        builder = make_builder()
        buildset = make_buildset(builds=[make_build(builder, 'running', '',
                                                    started=started)])

        response = self._fetch(make_waterfall([buildset], [builder]))

        self.assertIn('class="wf-build-time"', response.text)
        self.assertIn('data-since="{}"'.format(expected), response.text)

    def test_a_running_step_carries_its_start(self):
        started = datetime.datetime(2026, 12, 6, 11, 0, 0)
        expected = int(started.replace(
            tzinfo=datetime.timezone.utc).timestamp())
        builder = make_builder()
        steps = [make_step('Linter checks', 'running', 'st1', '',
                           started=started)]
        buildset = make_buildset(builds=[make_build(builder, steps=steps)])

        response = self._fetch(make_waterfall([buildset], [builder]))

        self.assertIn('class="wf-step-time"', response.text)
        self.assertIn('data-since="{}"'.format(expected), response.text)

    def test_the_square_keeps_its_own_wrapper(self):
        # the small screen shows the square, and it lives in a wrapper so the
        # breakpoint can hide it without a script
        builder = make_builder()
        buildset = make_buildset(builds=[make_build(builder)])

        response = self._fetch(make_waterfall([buildset], [builder]))

        self.assertIn('class="wf-flat"', response.text)

    def test_a_build_without_steps_has_only_the_header(self):
        builder = make_builder()
        buildset = make_buildset(builds=[make_build(builder)])

        response = self._fetch(make_waterfall([buildset], [builder]))

        self.assertEqual(1, response.text.count('class="wf-build"'))
        self.assertEqual(0, response.text.count('class="wf-step"'))

    def test_unknown_status_is_a_dashed_square(self):
        builder = make_builder()
        buildset = make_buildset(builds=[make_build(builder, 'no builds', '')])

        response = self._fetch(make_waterfall([buildset], [builder]))

        self.assertIn('square is-pending', response.text)

    def test_legend_has_pending_with_its_colour(self):
        # pending is queued, not skipped: there is no skipped status, and the
        # pending square is yellow like the cell
        builder = make_builder()
        buildset = make_buildset(builds=[make_build(builder)])

        response = self._fetch(make_waterfall([buildset], [builder]))

        self.assertIn('<span class="square" data-status="pending"></span>',
                      response.text)
        self.assertNotIn('pending / skipped', response.text)

    def test_legend_only_shows_with_rows(self):
        response = self._fetch(make_waterfall())

        self.assertNotIn('wf-legend', response.text)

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

    def test_the_empty_page_watches_the_stream(self):
        # the page without a table is the one that most needs the socket:
        # the first buildset arrives there and only a reload draws it
        response = self._fetch(make_waterfall())

        self.assertIn('data-stream-url="/juca/tupi/stream"', response.text)
        self.assertNotIn('class="waterfall"', response.text)

    def test_running_buildset_carries_its_start(self):
        # the page ticks this value, so it has to be an absolute instant and
        # not the duration the row was rendered with
        started = datetime.datetime(2026, 12, 6, 11, 0, 0)
        buildset = make_buildset(total_time='', started=started)
        expected = int(started.replace(
            tzinfo=datetime.timezone.utc).timestamp())

        response = self._fetch(make_waterfall([buildset], []))

        self.assertIn('data-since="{}"'.format(expected), response.text)

    def test_finished_buildset_has_no_clock(self):
        buildset = make_buildset(total_time='0:04:56')

        response = self._fetch(make_waterfall([buildset], []))

        self.assertNotIn('data-since', response.text)

    def test_a_running_build_gets_a_gear(self):
        builder = make_builder()
        buildset = make_buildset(builds=[make_build(builder, 'running',
                                                    '0:00:40')])

        response = self._fetch(make_waterfall([buildset], [builder]))

        self.assertIn('class="gear is-on"', response.text)
        self.assertIn('sprite.svg?v=', response.text)
        self.assertIn('#cog', response.text)

    def test_a_finished_build_keeps_the_gear_slot(self):
        # the slot holds its place, otherwise the square would jump when the
        # gear appears and disappears
        builder = make_builder()
        buildset = make_buildset(builds=[make_build(builder)])

        response = self._fetch(make_waterfall([buildset], [builder]))

        self.assertIn('class="gear"', response.text)
        self.assertNotIn('gear is-on', response.text)


def make_repo():
    repo = SimpleNamespace(id='1', name='tupi', full_name='juca/tupi')
    repo.start_build = AsyncMock()
    return repo


class RerunTest(BaseViewTest):

    url = URL + '/rerun'

    def _fetch(self, waterfall):
        with patch.object(WaterfallInterface, 'get',
                          AsyncMock(return_value=waterfall)):
            return self.get(URL, cookies=login_cookies())

    def _post(self, data, repo=None, error=None, cookies=None, buildsets=None):
        getter = AsyncMock(return_value=repo, side_effect=error)
        lister = AsyncMock(return_value=buildsets or [])

        with patch.object(RepositoryInterface, 'get', getter), \
                patch.object(BuildSetInterface, 'list', lister):
            return self.post(self.url, data=data,
                             cookies=cookies or login_cookies())

    def test_buildset(self):
        repo = make_repo()

        response = self._post({'branch': 'master',
                               'named_tree': '8f3a2c1aabbccdd'}, repo=repo)

        self.assertEqual(200, response.status_code)
        self.assertEqual({'rerun': 'buildset'}, response.json())
        repo.start_build.assert_awaited_once_with(
            'master', None, '8f3a2c1aabbccdd')

    def test_build(self):
        repo = make_repo()

        response = self._post({'branch': 'master', 'builder': 'b1',
                               'named_tree': '8f3a2c1aabbccdd'}, repo=repo)

        self.assertEqual({'rerun': 'build'}, response.json())
        repo.start_build.assert_awaited_once_with(
            'master', 'b1', '8f3a2c1aabbccdd')

    def test_the_answer_points_to_the_build_it_created(self):
        # the page follows this url, so the rerun and the navigation are one
        # round trip and not two sources racing
        repo = make_repo()
        build = make_build(make_builder(), uuid='bu2')
        buildsets = [make_buildset(builds=[build])]

        response = self._post({'branch': 'master', 'builder': 'b1',
                               'named_tree': '8f3a2c1aabbccdd'},
                              repo=repo, buildsets=buildsets)

        self.assertEqual({'rerun': 'build',
                          'url': '/juca/tupi/build/bu2'}, response.json())

    def test_the_search_asks_for_the_builds_of_the_branch(self):
        repo = make_repo()
        lister = AsyncMock(return_value=[])

        with patch.object(RepositoryInterface, 'get',
                          AsyncMock(return_value=repo)), \
                patch.object(BuildSetInterface, 'list', lister):
            self.post(self.url, data={'branch': 'fix/symlink',
                                      'builder': 'b1',
                                      'named_tree': '8f3a2c1'},
                      cookies=login_cookies())

        args = lister.call_args
        self.assertEqual('juca/tupi', args[0][1])
        self.assertFalse(args[1]['summary'])
        self.assertEqual('fix/symlink', args[1]['branch'])

    def test_a_buildset_of_another_commit_is_skipped(self):
        # a push can land between the rerun and the answer
        repo = make_repo()
        buildsets = [make_buildset('bs2', commit='another',
                                   builds=[make_build(make_builder(),
                                                      uuid='bu9')]),
                     make_buildset(builds=[make_build(make_builder(),
                                                      uuid='bu2')])]

        response = self._post({'branch': 'master', 'builder': 'b1',
                               'named_tree': '8f3a2c1aabbccdd'},
                              repo=repo, buildsets=buildsets)

        self.assertEqual('/juca/tupi/build/bu2', response.json()['url'])

    def test_without_a_build_of_the_builder(self):
        repo = make_repo()
        other = make_builder('lint', 'b2')
        buildsets = [make_buildset(builds=[make_build(other)])]

        response = self._post({'branch': 'master', 'builder': 'b1',
                               'named_tree': '8f3a2c1aabbccdd'},
                              repo=repo, buildsets=buildsets)

        self.assertEqual({'rerun': 'build'}, response.json())

    def test_a_failed_search_keeps_the_rerun(self):
        # the build is scheduled by then, so a hole that cannot list the
        # buildset must not turn a scheduled build into an error
        lister = AsyncMock(side_effect=ToxicClientException('boom', 'error'))

        with patch.object(RepositoryInterface, 'get',
                          AsyncMock(return_value=make_repo())), \
                patch.object(BuildSetInterface, 'list', lister):
            response = self.post(self.url, data={'branch': 'master',
                                                 'builder': 'b1',
                                                 'named_tree': '8f3a2c1'},
                                 cookies=login_cookies())

        self.assertEqual(200, response.status_code)
        self.assertEqual({'rerun': 'build'}, response.json())

    def test_a_buildset_rerun_has_no_url(self):
        # it does not leave the waterfall, so there is nothing to open
        lister = AsyncMock(return_value=[])

        with patch.object(RepositoryInterface, 'get',
                          AsyncMock(return_value=make_repo())), \
                patch.object(BuildSetInterface, 'list', lister):
            response = self.post(self.url, data={'branch': 'master'},
                                 cookies=login_cookies())

        self.assertEqual({'rerun': 'buildset'}, response.json())
        self.assertFalse(lister.called)

    def test_without_a_named_tree(self):
        repo = make_repo()

        self._post({'branch': 'master'}, repo=repo)

        repo.start_build.assert_awaited_once_with('master', None, None)

    def test_without_a_session(self):
        response = self._post({'branch': 'master'}, repo=make_repo(),
                              cookies={'other': 'cookie'})

        self.assertEqual(401, response.status_code)

    def test_without_a_branch(self):
        repo = make_repo()

        response = self._post({}, repo=repo)

        self.assertEqual(400, response.status_code)
        repo.start_build.assert_not_awaited()

    def test_repository_does_not_exist(self):
        response = self._post({'branch': 'master'},
                              error=RepositoryDoesNotExist())

        self.assertEqual(404, response.status_code)

    def test_not_enough_perms(self):
        response = self._post({'branch': 'master'}, error=NotEnoughPerms())

        self.assertEqual(403, response.status_code)

    def test_buttons_on_the_page(self):
        builder = make_builder()
        buildset = make_buildset(builds=[make_build(builder)])

        response = self._fetch(make_waterfall([buildset], [builder]))

        self.assertEqual(2, response.text.count('type="button" data-rerun'))
        self.assertIn('data-url="/juca/tupi/waterfall/rerun"', response.text)
        self.assertIn('data-builder="b1"', response.text)
        self.assertIn('Rerun buildset', response.text)
        self.assertIn('Rerun build', response.text)
        # the answer of a rerun carries the page of the new build, and none
        # of the buttons here may follow it
        self.assertNotIn('data-open', response.text)

    def test_button_for_a_builder_without_a_build(self):
        builders = [make_builder('build', 'b1'), make_builder('lint', 'b2')]
        buildset = make_buildset(builds=[make_build(builders[0])])

        response = self._fetch(make_waterfall([buildset], builders))

        self.assertEqual(3, response.text.count('type="button" data-rerun'))
        self.assertIn('data-builder="b2"', response.text)

    def test_stream_urls(self):
        # the stream lives in the main element, because the page with no
        # buildset has no table, and the rerun url lives in the table,
        # because only a row asks for a rerun
        builder = make_builder()
        buildset = make_buildset(builds=[make_build(builder)])

        response = self._fetch(make_waterfall([buildset], [builder]))

        self.assertIn('data-stream-url="/juca/tupi/stream"', response.text)
        self.assertIn('data-rerun-url="/juca/tupi/waterfall/rerun"',
                      response.text)
        self.assertIn('<table class="waterfall" '
                      'data-rerun-url="/juca/tupi/waterfall/rerun"\n'
                      '             data-build-url="/juca/tupi/build/"\n'
                      '             data-cancel-url="/juca/tupi/buildset/">',
                      response.text)
        self.assertIn('data-buildset="bs1"', response.text)
        self.assertIn('<td data-builder="b1">', response.text)

    def test_the_build_links_point_to_the_build_page(self):
        # the square of the small screen and the block of the big one are the
        # two ways into the build, and both are links
        builder = make_builder()
        buildset = make_buildset(builds=[make_build(builder)])

        response = self._fetch(make_waterfall([buildset], [builder]))

        self.assertIn('<a class="square" href="/juca/tupi/build/bd1"',
                      response.text)
        self.assertIn('<a class="wf-build" href="/juca/tupi/build/bd1"',
                      response.text)

    def test_sprite_url_is_versioned(self):
        # a browser that cached the old sprite would not find a new symbol
        response = self._fetch(make_waterfall())

        self.assertIn('spriteUrl: "/static/sprite.svg?v=', response.text)

    def test_status_map_for_the_script(self):
        # the script paints the squares of the new rows with this table
        response = self._fetch(make_waterfall())

        self.assertIn('TOXIC_STATUS', response.text)
        self.assertIn('"fail"', response.text)


class ErrorPageTest(TestCase):

    def setUp(self):
        super().setUp()
        self.client = TestClient(create_app(), follow_redirects=False)

    def test_unknown_page(self):
        response = self.client.get('/no/such/page')

        self.assertEqual(404, response.status_code)
        self.assertIn('Page not found.', response.text)
        self.assertIn('<html', response.text)


class LayoutTest(TestCase):

    """The stylesheet is the other half of the markup the server writes."""

    def setUp(self):
        super().setUp()
        self.css = (STATIC_DIR / 'style.css').read_text()

    def test_the_first_column_is_left_aligned(self):
        # .waterfall td wins on specificity over .wf-commit, so the rule has
        # to name the element as well, otherwise the title is centred
        self.assertIn('.waterfall td { padding', self.css)
        self.assertIn('.waterfall td.wf-commit { text-align: left; }',
                      self.css)

    def test_the_square_is_centred_in_the_cell(self):
        # the gear and the rerun button sit in the cell too, and in the flow
        # they would push the square off centre under its header
        self.assertIn('.waterfall tbody td > .rerun {\n  position: absolute',
                      self.css)
        self.assertIn('left: calc(50% + 14px)', self.css)

    def test_the_first_column_keeps_its_sticky_position(self):
        # position relative on the cell would beat the sticky of the column
        self.assertIn('td:not(.wf-commit) { position: relative; }', self.css)

    def test_the_small_screen_keeps_the_square(self):
        # both shapes live in the cell and the breakpoint picks one, so the
        # window can be resized without a script
        self.assertIn('.wf-flat { display: none; }', self.css)
        self.assertIn('@media (max-width: 900px) {\n'
                      '  .wf-flat { display: block; }\n'
                      '  .wf-blocks { display: none; }', self.css)

    def test_the_exception_block_is_the_old_purple(self):
        self.assertIn('--status-block: #75094a;', self.css)

    def test_the_rows_are_not_a_spreadsheet(self):
        # the gap between the rows is what the old waterfall had between its
        # blocks: no hairline border and no zebra stripe
        self.assertIn('border-collapse: separate;', self.css)
        self.assertIn('border-spacing: 0 4px;', self.css)
        self.assertIn('.waterfall td { padding: 6px 12px; '
                      'text-align: center; }', self.css)
        self.assertNotIn('.waterfall tbody tr:nth-child(even)', self.css)

    def test_the_builder_header_is_painted_by_its_status(self):
        self.assertIn('.builder-chip[data-status] {', self.css)

    def test_a_new_row_slides_in_and_pushes_the_others(self):
        # the row below a new one starts shifted back up by the distance it
        # was pushed, which the script measures and puts in the property
        self.assertIn('.waterfall tr.is-new > td {', self.css)
        self.assertIn('animation: row-arrived 0.5s ease-out,', self.css)
        self.assertIn('animation: row-pushed 0.5s ease-out;', self.css)
        self.assertIn('@keyframes row-pushed {', self.css)
        self.assertIn('var(--row-push, 0px)', self.css)

    def test_a_new_step_slides_into_the_stack(self):
        # a step that starts arrives inside a rebuilt cell, so the block is
        # marked by the script and the animation is the same one of a row
        self.assertIn('.wf-step.is-new { animation: step-arrived 0.5s '
                      'ease-out; }', self.css)
        self.assertIn('@keyframes step-arrived {', self.css)

    def test_the_step_duration_keeps_to_the_right(self):
        # the row is space-between and has three children now, so the free
        # space goes to the auto margin instead of between them
        self.assertIn('.wf-step-time,\n.wf-build-time {\n  flex-shrink: 0;\n'
                      '  margin-left: auto;', self.css)

    def test_the_blocks_start_at_the_top_of_the_cell(self):
        # the default of a td is middle, so a cell with one block floats down
        # to the middle of the row and its Build #N line loses the alignment
        # with the neighbour that has two
        self.assertIn('.waterfall td { vertical-align: top; }', self.css)

    def test_the_builder_header_is_sized_and_lifted(self):
        # the same two layers of the blocks, so the header and the cells
        # read as the same material
        self.assertIn('padding: 9px 12px;', self.css)
        self.assertIn('font-size: 0.82rem;', self.css)
        self.assertIn('box-shadow: 0 1px 2px var(--shadow-soft), '
                      '0 3px 8px var(--shadow-color);', self.css)

    def test_the_chip_keeps_only_the_lower_corners_rounded(self):
        # the top edge of the chip is against the bar, so the rounding is
        # only at the bottom
        self.assertIn('border-radius: 0 0 var(--radius) var(--radius);',
                      self.css)

    def test_the_builder_band_sits_against_the_bar(self):
        # border-spacing draws over the first row too, and the chip is one
        # line in a row made tall by the repo label: without the top
        # alignment it floats to the middle of the header
        self.assertIn('padding: 0 12px;', self.css)
        self.assertIn('margin-top: -4px;', self.css)
        self.assertIn('.wf-repo {\n  display: block;', self.css)

    def test_the_blocks_float_over_the_sheet(self):
        # two layers: the tight one draws the edge of the block, the wide one
        # carries it above the sheet. The colour tokens are light-dark(), so
        # the shadow follows the theme instead of a fixed black
        self.assertIn('box-shadow: 0 1px 2px var(--shadow-soft), '
                      '0 3px 8px var(--shadow-color);', self.css)

    def test_the_block_lifts_on_hover(self):
        self.assertIn('transform: translateY(-1px);', self.css)
        self.assertIn('box-shadow: 0 1px 2px var(--shadow-soft), '
                      '0 6px 14px var(--shadow-color);', self.css)
        self.assertIn('transition: filter 0.12s ease, transform 0.12s ease,',
                      self.css)

    def test_the_waterfall_trimmed_the_sheet(self):
        # the builders sit at the top of the sheet, so this page pads less
        # than the others and the rules name it to leave them alone
        self.assertIn('.waterfall-main { padding: 0 8px; }', self.css)
        self.assertIn('.waterfall-main .main-inner { padding: 0 18px 36px; }',
                      self.css)

    def test_the_table_has_no_card_around_it(self):
        # the blocks sit on the sheet itself, so the wrapper keeps only the
        # scroll of a narrow window
        self.assertIn('.waterfall-wrap { overflow-x: auto; }', self.css)
        self.assertNotIn('[data-theme="dark"] .waterfall-wrap', self.css)

    def test_the_sticky_cells_are_painted_with_the_sheet(self):
        # a sticky cell has to be opaque and in the tone of what it covers,
        # otherwise the first column shows a stripe over the page
        self.assertIn('.waterfall thead .wf-commit { background: '
                      'var(--sheet); }', self.css)
        self.assertNotIn('.waterfall thead .wf-commit { background: '
                         'var(--surface); }', self.css)


class HelpersTest(TestCase):

    def test_builder_status_of_a_builder_with_no_build(self):
        returned = waterfall._builder_status([make_buildset()],
                                             make_builder())

        self.assertEqual('', returned)

    def test_builder_status_of_a_status_with_no_colour(self):
        builder = make_builder()
        buildset = make_buildset(builds=[make_build(builder, 'no builds',
                                                    '')])

        self.assertEqual('',
                         waterfall._builder_status([buildset], builder))

    def test_builder_status_skips_the_builds_of_other_builders(self):
        one = make_builder('build', 'b1')
        other = make_builder('lint', 'b2')
        buildset = make_buildset(builds=[make_build(other, 'fail')])

        self.assertEqual('', waterfall._builder_status([buildset], one))
        self.assertEqual('fail',
                         waterfall._builder_status([buildset], other))

    def test_builder_status_falls_to_an_older_buildset(self):
        builder = make_builder()
        newest = make_buildset('bs2')
        older = make_buildset('bs1', builds=[make_build(builder, 'fail')])

        self.assertEqual('fail', waterfall._builder_status([newest, older],
                                                           builder))

    def test_the_cell_carries_the_block_shape(self):
        build = make_build(make_builder(), steps=[make_step()])

        returned = waterfall._square(build)

        self.assertEqual('success', returned['block_css'])
        self.assertEqual(1, returned['number'])
        self.assertEqual('bd1', returned['build_uuid'])
        self.assertEqual([{'name': 'Linter checks', 'uuid': 'st1',
                           'css': 'success', 'label': 'passing',
                           'duration': '12s', 'since': None}],
                         returned['steps'])

    def test_a_status_with_no_colour_still_paints_its_block(self):
        build = make_build(make_builder(), 'no builds', '')

        returned = waterfall._square(build)

        # the square of that status is a dashed outline, and the block of the
        # same status still needs a colour
        self.assertEqual('', returned['css'])
        self.assertEqual('pending', returned['block_css'])

    def test_step_without_a_name_or_an_id(self):
        returned = waterfall._step(SimpleNamespace(status=None))

        self.assertEqual('', returned['name'])
        self.assertEqual('', returned['uuid'])
        self.assertEqual('pending', returned['css'])

    def test_square_title_without_a_duration(self):
        build = make_build(make_builder(), 'pending', '')

        returned = waterfall._square(build)

        self.assertEqual('build \u00b7 pending', returned['title'])

    def test_square_without_a_status(self):
        build = SimpleNamespace(builder=make_builder(), status=None,
                                total_time=None)

        returned = waterfall._square(build)

        self.assertEqual('build', returned['title'])
        self.assertEqual([], returned['steps'])
        self.assertEqual('', returned['build_uuid'])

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
