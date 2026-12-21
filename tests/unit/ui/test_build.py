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
from unittest.mock import AsyncMock, patch

from toxiccommon.exceptions import NotEnoughPerms
from toxiccommon.interfaces import BuildInterface, RepositoryInterface, \
    StepInterface
from toxiccore.exceptions import ToxicClientException

from tests import async_test
from tests.unit.ui.base import BaseViewTest, login_cookies
from tests.unit.ui.test_stream import FakeSubscriber, FakeWebSocket
from toxicwebui.ui import stream
from toxicwebui.ui.views import build
from toxicwebui.ui.views.utils import repository_full_name

URL = '/juca/tupi/build/bd1'


def make_repo(full_name='juca/tupi'):
    # a dict, because ``repository`` is not a reference of
    # ``BuildInterface``: the master's dict arrives as it was sent
    return {'id': '1', 'name': full_name.split('/')[-1],
            'full_name': full_name}


def make_builder(name='functional', builder_id='b1'):
    return SimpleNamespace(id=builder_id, name=name)


def make_step(name='setup', status='success', uuid='st1', total_time='0:00:11',
              command='git clone --depth 1', index=0):
    return SimpleNamespace(name=name, status=status, uuid=uuid,
                           total_time=total_time, command=command,
                           index=index)


def make_build(status='fail', number=128, uuid='bd1', steps=None,
               total_time='0:00:48', started=None, repository=None,
               commit='4d1e9b7aabbcc', commit_title='Deny openat2',
               commit_author='Juca Crispim <juca@poraodojuca.dev>',
               commit_branch='main', builder=None):
    return SimpleNamespace(uuid=uuid, number=number, status=status,
                           total_time=total_time, started=started,
                           steps=steps or [],
                           repository=repository or make_repo(),
                           commit=commit, commit_title=commit_title,
                           commit_author=commit_author,
                           commit_branch=commit_branch,
                           builder=builder or make_builder())


def make_output(output):
    return SimpleNamespace(output=output)


class BuildTest(BaseViewTest):

    def _fetch(self, build_obj=None, outputs=None, error=None, url=URL,
               cookies=None):
        getter = AsyncMock(return_value=build_obj, side_effect=error)
        outputs = outputs or {}

        async def step_get(user, uuid):
            answer = outputs.get(uuid, '')
            if isinstance(answer, Exception):
                raise answer
            return make_output(answer)

        with patch.object(BuildInterface, 'get', getter), \
             patch.object(StepInterface, 'get', AsyncMock(
                 side_effect=step_get)):
            return self.get(url, cookies=cookies or login_cookies())

    def test_without_cookie(self):
        response = self._fetch(cookies={'other': 'cookie'})

        self.assertEqual(303, response.status_code)
        self.assertEqual('/login', response.headers['location'])

    def test_build_does_not_exist(self):
        # the hole has no code for an unknown build, so it arrives as a
        # generic client error and the page answers with a 404
        response = self._fetch(error=ToxicClientException('missing', 'error'))

        self.assertEqual(404, response.status_code)
        self.assertIn('Page not found.', response.text)

    def test_not_enough_perms(self):
        response = self._fetch(error=NotEnoughPerms())

        self.assertEqual(403, response.status_code)
        self.assertIn('You are not allowed to see this page.', response.text)

    def test_the_build_of_another_repository(self):
        build_obj = make_build(repository=make_repo('juca/caged'))

        response = self._fetch(build_obj)

        self.assertEqual(404, response.status_code)

    def test_a_repository_that_is_an_object(self):
        # the hole sends a dict today, but a reference added to the
        # interface would turn it into an object and this page would 404
        repository = SimpleNamespace(full_name='juca/tupi')

        response = self._fetch(make_build(repository=repository))

        self.assertEqual(200, response.status_code)

    def test_page_head(self):
        response = self._fetch(make_build())

        self.assertIn('tupi', response.text)
        self.assertIn('data-url="/juca/tupi/waterfall/rerun"', response.text)
        self.assertIn('href="/juca/tupi/waterfall"', response.text)
        self.assertIn('4d1e9b7a', response.text)

    def test_the_crumb_links_the_repository(self):
        # every crumb says owner/name and the name leads to the buildsets of
        # the repository, not to the waterfall
        response = self._fetch(make_build())

        crumb = response.text.split('class="crumb"')[1].split('</nav>')[0]
        self.assertIn('<a href="/juca/tupi">juca/tupi</a>', crumb)

    def test_the_card_carries_the_build(self):
        response = self._fetch(make_build())

        self.assertIn('data-build-card', response.text)
        self.assertIn('data-build="bd1"', response.text)
        self.assertIn('data-status="fail"', response.text)
        self.assertIn('Build #128', response.text)
        self.assertIn('data-build-label>failing', response.text)
        self.assertIn('functional', response.text)
        self.assertIn('data-build-duration>48s<', response.text)

    def test_the_commit_box(self):
        response = self._fetch(make_build())

        self.assertIn('data-copy="4d1e9b7aabbcc"', response.text)
        self.assertIn('>4d1e9b7a<', response.text)
        self.assertIn('Deny openat2', response.text)
        self.assertIn('juca@poraodojuca.dev', response.text)
        self.assertIn('main', response.text)

    def test_started_at_is_text(self):
        started = datetime.datetime(2026, 12, 6, 4, 12, 8)

        response = self._fetch(make_build(started=started))

        self.assertIn('2026-12-06 04:12:08', response.text)

    def test_a_finished_build_has_no_clock(self):
        response = self._fetch(make_build(total_time='0:00:48'))

        self.assertNotIn('data-since', response.text)
        self.assertIn('48s', response.text)

    def test_a_running_build_counts_from_its_start(self):
        started = datetime.datetime(2026, 12, 6, 4, 0, 0)
        expected = int(started.replace(
            tzinfo=datetime.timezone.utc).timestamp())

        response = self._fetch(make_build(total_time='', started=started))

        self.assertIn('data-since="{}"'.format(expected), response.text)

    def test_the_stream_url_and_the_build_of_the_page(self):
        # the socket is of the repository, so the page holds the uuid of the
        # build it shows to leave the events of the other builds alone
        response = self._fetch(make_build())

        self.assertIn('data-stream-url="/juca/tupi/build/bd1/stream"',
                      response.text)
        self.assertIn('data-build="bd1"', response.text)

    def test_one_block_per_step(self):
        steps = [make_step('setup', 'success', 'st1'),
                 make_step('functional', 'fail', 'st4', '0:00:48',
                           'pytest tests/functional -q')]

        response = self._fetch(make_build(steps=steps))

        self.assertEqual(2, response.text.count('class="step"'))
        self.assertIn('data-step="st1"', response.text)
        self.assertIn('data-step="st4"', response.text)
        self.assertIn('pytest tests/functional -q', response.text)
        self.assertIn('data-step-label>failing', response.text)

    def test_the_failed_step_is_open(self):
        steps = [make_step('setup', 'success', 'st1'),
                 make_step('functional', 'fail', 'st2')]

        response = self._fetch(make_build(steps=steps))

        self.assertIn('data-step="st2" open>', response.text)
        self.assertNotIn('data-step="st1" open>', response.text)

    def test_the_step_duration(self):
        steps = [make_step('setup', 'success', 'st1', '0:01:18')]

        response = self._fetch(make_build(steps=steps))

        self.assertIn('data-step-duration>1m 18s', response.text)

    def test_the_output_of_each_step(self):
        steps = [make_step('setup', 'success', 'st1'),
                 make_step('build', 'success', 'st2')]
        outputs = {'st1': 'downloaded 42 modules', 'st2': 'build ok'}

        response = self._fetch(make_build(steps=steps), outputs=outputs)

        self.assertIn('downloaded 42 modules', response.text)
        self.assertIn('build ok', response.text)

    def test_the_output_is_kept_in_the_order_of_the_steps(self):
        # the outputs are asked for in parallel, and zip pairs them by
        # position: a gather that reordered them would put the log of one
        # step under the name of another
        steps = [make_step('one', 'success', 'st1'),
                 make_step('two', 'success', 'st2')]
        outputs = {'st1': 'first', 'st2': 'second'}

        response = self._fetch(make_build(steps=steps), outputs=outputs)

        self.assertLess(response.text.index('one'),
                        response.text.index('first'))
        self.assertLess(response.text.index('first'),
                        response.text.index('second'))

    def test_the_output_is_escaped(self):
        # the log is what the build printed, and a build that prints html
        # would otherwise write the page
        steps = [make_step('setup', 'success', 'st1')]
        outputs = {'st1': '<script>alert(1)</script>'}

        response = self._fetch(make_build(steps=steps), outputs=outputs)

        self.assertIn('&lt;script&gt;alert(1)&lt;/script&gt;', response.text)
        self.assertNotIn('<script>alert(1)', response.text)

    def test_a_step_without_output_keeps_its_terminal(self):
        # the page of a finished build opens the terminal of every step, and
        # a step without output has nothing to write in it
        steps = [make_step('docs', 'pending', 'st5', '')]

        response = self._fetch(make_build(steps=steps))

        self.assertIn('class="term" data-output', response.text)

    def test_a_step_the_hole_cannot_answer_for(self):
        # one failed request does not cost the page the other terminals
        steps = [make_step('setup', 'success', 'st1'),
                 make_step('build', 'success', 'st2')]
        outputs = {'st1': 'cloned',
                   'st2': ToxicClientException('gone', 'error')}

        response = self._fetch(make_build(steps=steps), outputs=outputs)

        self.assertEqual(200, response.status_code)
        self.assertIn('cloned', response.text)

    def test_a_build_without_steps(self):
        response = self._fetch(make_build(steps=[]))

        self.assertEqual(200, response.status_code)
        self.assertIn('class="steps" data-steps', response.text)
        self.assertNotIn('class="step"', response.text)

    def test_the_follow_of_the_output_is_one_button_for_the_page(self):
        # the page follows every terminal, so there is one toggle and not one
        # per step. It starts on, and the state lives in the button for the
        # navigation shim, which runs the script again
        steps = [make_step('setup', 'success', 'st1'),
                 make_step('build', 'success', 'st2', '0:00:11', 'make')]

        response = self._fetch(make_build(steps=steps))

        self.assertEqual(1, response.text.count('data-follow-all'))
        self.assertIn('aria-pressed="true"', response.text)
        self.assertNotIn('data-follow>', response.text)

    def test_the_cancel_button_of_a_running_build(self):
        response = self._fetch(make_build(status='running'))

        self.assertIn('data-cancel="build"', response.text)
        self.assertIn('data-url="/juca/tupi/build/bd1/cancel"',
                      response.text)

    def test_a_finished_build_has_no_cancel_button(self):
        # the master refuses to cancel a build that already ended, so the
        # button is not there for the reader to try
        response = self._fetch(make_build(status='success'))

        self.assertNotIn('data-cancel=', response.text)

    def test_the_rerun_button_of_the_build(self):
        response = self._fetch(make_build())

        self.assertIn('data-branch="main"', response.text)
        self.assertIn('data-named-tree="4d1e9b7aabbcc"', response.text)
        self.assertIn('data-builder="b1"', response.text)
        # only this button follows the build the rerun creates. The waterfall
        # asks for a rerun in the same route and has to stay where it is
        self.assertIn('data-open="build"', response.text)

    def test_in_portuguese(self):
        cookies = login_cookies()
        cookies['ui_locale'] = 'pt_BR'

        response = self._fetch(make_build(), cookies=cookies)

        self.assertIn('Rodar novamente', response.text)
        self.assertIn('passos', response.text)
        self.assertIn('Seguir saída', response.text)

    def test_the_tag_of_the_foreign_word_stays_in_the_card(self):
        # the catalogue marks the word with <i>, and the card shows it as
        # html, so the italic is what the reader sees
        cookies = login_cookies()
        cookies['ui_locale'] = 'pt_BR'

        response = self._fetch(make_build(), cookies=cookies)

        self.assertIn('<i>Builder</i>', response.text)

    def test_the_title_of_the_tab_is_text(self):
        # the title of a document is never parsed as html, so a tag there is
        # the tag written in the tab of the browser
        cookies = login_cookies()
        cookies['ui_locale'] = 'pt_BR'

        response = self._fetch(make_build(), cookies=cookies)

        title = response.text.split('<title>')[1].split('</title>')[0]
        self.assertNotIn('<i>', title)
        self.assertIn('tupi · Build #128', title)

    def test_the_labels_of_the_script_are_text(self):
        # the script writes these with textContent, so a tag would show up
        cookies = login_cookies()
        cookies['ui_locale'] = 'pt_BR'

        response = self._fetch(make_build(), cookies=cookies)

        labels = response.text.split('window.TOXIC_I18N = ')[1]
        labels = labels.split('};')[0]
        self.assertIn('build: "Build"', labels)
        self.assertNotIn('<i>', labels)


STEP_URL = '/juca/tupi/build/bd1/step/st1'


class StepPageTest(BaseViewTest):

    def _fetch(self, build_obj=None, step_obj=None, build_error=None,
               step_error=None, url=STEP_URL, cookies=None):
        build_get = AsyncMock(return_value=build_obj, side_effect=build_error)
        step_get = AsyncMock(return_value=step_obj, side_effect=step_error)

        with patch.object(BuildInterface, 'get', build_get), \
             patch.object(StepInterface, 'get', step_get):
            return self.get(url, cookies=cookies or login_cookies())

    def _build(self, **kw):
        steps = kw.pop('steps', [make_step()])
        return make_build(steps=steps, **kw)

    def _step(self, output='cloned\nok', **kw):
        step = make_step(**kw)
        step.output = output
        step.repository = make_repo()
        step.started = None
        return step

    def test_without_cookie(self):
        response = self._fetch(self._build(), self._step(),
                               cookies={'other': 'cookie'})

        self.assertEqual(303, response.status_code)
        self.assertEqual('/login', response.headers['location'])

    def test_build_does_not_exist(self):
        response = self._fetch(build_error=ToxicClientException('gone',
                                                                'error'))

        self.assertEqual(404, response.status_code)

    def test_not_enough_perms_on_the_build(self):
        response = self._fetch(build_error=NotEnoughPerms())

        self.assertEqual(403, response.status_code)

    def test_the_build_of_another_repository(self):
        build_obj = self._build(repository=make_repo('juca/caged'))

        response = self._fetch(build_obj, self._step())

        self.assertEqual(404, response.status_code)

    def test_a_step_that_is_not_in_the_build(self):
        # the path names the build, so a step of another build of the same
        # repository is not reachable under it
        response = self._fetch(self._build(steps=[make_step(uuid='other')]),
                               self._step())

        self.assertEqual(404, response.status_code)

    def test_step_does_not_exist(self):
        response = self._fetch(self._build(),
                               step_error=ToxicClientException('gone',
                                                               'error'))

        self.assertEqual(404, response.status_code)

    def test_not_enough_perms_on_the_step(self):
        response = self._fetch(self._build(), step_error=NotEnoughPerms())

        self.assertEqual(403, response.status_code)

    def test_the_step_of_another_repository(self):
        step = SimpleNamespace(name='setup', status='success', uuid='st1',
                               total_time='0:00:11', command='make',
                               repository=make_repo('juca/caged'))

        response = self._fetch(self._build(), step)

        self.assertEqual(404, response.status_code)

    def test_the_page_shows_the_step(self):
        step = self._step(name='Linter checks', status='fail',
                          total_time='0:01:20', command='flake8',
                          output='something failed')

        response = self._fetch(self._build(), step)

        self.assertEqual(200, response.status_code)
        self.assertIn('Linter checks', response.text)
        self.assertIn('flake8', response.text)
        self.assertIn('data-step="st1"', response.text)
        self.assertIn('data-status="fail"', response.text)
        self.assertIn('data-step-duration', response.text)
        self.assertIn('1m 20s', response.text)
        self.assertIn('something failed', response.text)

    def test_the_page_shows_the_output_escaped(self):
        response = self._fetch(self._build(),
                               self._step(output='<script>x</script>'))

        self.assertIn('&lt;script&gt;x&lt;/script&gt;', response.text)
        self.assertNotIn('<script>x</script>', response.text)

    def test_the_page_opens_the_step_and_its_stream(self):
        response = self._fetch(self._build(), self._step())

        self.assertIn('data-focus open', response.text)
        self.assertIn('data-stream-url="/juca/tupi/build/bd1/stream"',
                      response.text)
        self.assertIn('href="/juca/tupi/build/bd1"', response.text)
        self.assertIn('href="/juca/tupi/waterfall"', response.text)

    def test_the_step_belongs_to_the_build(self):
        # the page speaks for the build of the path, so the builder and the
        # number come from it
        response = self._fetch(self._build(number=77), self._step())

        self.assertIn('Build #77', response.text)
        self.assertIn('functional', response.text)


class HelpersTest(BaseViewTest):

    def test_output_of_a_step_that_failed(self):
        step = make_step()
        error = ToxicClientException('gone', 'error')

        blocks = build._step(step, error)

        self.assertEqual('', blocks['output'])

    def test_step_without_a_name_or_an_id(self):
        returned = build._step(SimpleNamespace(status=None), None)

        self.assertEqual('', returned['name'])
        self.assertEqual('', returned['uuid'])
        self.assertEqual('', returned['command'])
        self.assertEqual('', returned['output'])
        self.assertEqual('pending', returned['css'])

    def test_build_without_a_builder(self):
        returned = build._build(SimpleNamespace(status=None))

        self.assertEqual('', returned['builder'])
        self.assertEqual('', returned['builder_id'])
        self.assertEqual('', returned['number'])
        self.assertEqual('', returned['commit'])
        self.assertEqual('', returned['started'])
        self.assertEqual(0, returned['steps'])

    def test_repository_full_name_without_one(self):
        # ``name`` alone does not say who owns the repository, so it is not
        # a full name and the page answers 404
        self.assertEqual('', repository_full_name(
            SimpleNamespace(name='tupi')))
        self.assertEqual('', repository_full_name(None))
        self.assertEqual('', repository_full_name({}))

    def test_the_commit_comes_before_the_branch_of_the_build(self):
        # a buildset of a branch that was deleted still has its commit
        returned = build._build(SimpleNamespace(status='success',
                                                commit_branch=None,
                                                branch='main'))

        self.assertEqual('main', returned['branch'])


class StreamTest(BaseViewTest):

    """The socket of the page asks for the step output, and nothing else."""

    @async_test
    async def test_asks_for_the_output_of_the_steps(self):
        websocket = FakeWebSocket(cookies=login_cookies())
        subscriber = FakeSubscriber()
        subscribe = AsyncMock(return_value=subscriber)
        getter = AsyncMock(return_value=SimpleNamespace(id='repo1'))

        with patch.object(RepositoryInterface, 'get', getter), \
                patch.object(stream, 'subscribe', subscribe):
            await build.stream_build(websocket, 'juca', 'tupi', 'bd1')

        self.assertEqual('juca/tupi', getter.call_args[1]['repo_name_or_id'])
        self.assertEqual('repo1', subscribe.call_args[0][1])
        self.assertEqual(stream.BUILD_EVENTS, subscribe.call_args[0][2])
        self.assertEqual([{'event_type': 'ready'}], websocket.sent)
        self.assertTrue(subscriber.closed)

    @async_test
    async def test_without_a_session(self):
        websocket = FakeWebSocket()
        subscribe = AsyncMock()

        with patch.object(stream, 'subscribe', subscribe):
            await build.stream_build(websocket, 'juca', 'tupi', 'bd1')

        self.assertEqual(stream.WS_UNAUTHORIZED, websocket.closed_code)
        self.assertFalse(subscribe.called)
