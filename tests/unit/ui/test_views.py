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
import re
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from toxiccommon.interfaces import RepositoryInterface, UserInterface
from tests.unit.ui.base import BaseViewTest, login_cookies, make_user
from toxicwebui.ui import session, templating

# the browser specs and their runner, checked from here because neither
# needs python to be useful
JS_DIR = Path(__file__).parents[2] / 'js'


def make_repo(name='tupi', status='success', commit='8f3a2c1aabbccdd',
              title='Fix the symlink escape', total_time=80, started=None,
              full_name=None, enabled=True):
    """Returns a repository as the hole sends it."""

    buildset = None
    if commit or title or started:
        started = started or datetime.datetime(2026, 12, 6, 11, 0, 0)
        buildset = SimpleNamespace(commit=commit, title=title,
                                   started=started, total_time=total_time)

    return SimpleNamespace(id='1', name=name, enabled=enabled, status=status,
                           last_buildset=buildset,
                           full_name=full_name or 'juca/{}'.format(name))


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

    def test_the_labels_of_the_script_are_text(self):
        # every page carries this block, and the scripts write the labels
        # with textContent: a tag of the catalogue shows up in the page
        repo = make_repo()
        cookies = dict(login_cookies(), ui_locale='pt_BR')

        with self._list([repo]):
            response = self.get('/', cookies=cookies)

        labels = response.text.split('window.TOXIC_I18N = ')[1].split('};')[0]
        self.assertNotIn('<i>', labels)
        self.assertNotIn('<b>', labels)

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

    def test_a_repository_without_a_name_keeps_its_card(self):
        # the name comes from the hole, and a card without one used to take
        # the page down in the filter of the view transition name
        repo = make_repo(name=None, full_name='juca/tupi')

        with self._list([repo]):
            response = self.get('/', cookies=login_cookies())

        self.assertEqual(200, response.status_code)
        self.assertIn('view-transition-name: repo-tupi', response.text)
        self.assertIn('href="/juca/tupi/waterfall"', response.text)

    def test_the_cards_carry_the_data_the_stream_needs(self):
        with self._list([make_repo()]):
            response = self.get('/', cookies=login_cookies())

        self.assertIn('data-stream-url="/stream"', response.text)
        self.assertIn('data-repo-id="1"', response.text)
        # the button copies the whole hash, and shows the short one
        self.assertIn('data-copy="8f3a2c1aabbccdd"', response.text)
        self.assertIn('>8f3a2c1<', response.text)

    def test_no_cards_means_no_stream(self):
        with self._list([]):
            response = self.get('/', cookies=login_cookies())

        self.assertNotIn('data-stream-url', response.text)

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

    def test_card_links_to_the_waterfall(self):
        with self._list([make_repo()]):
            response = self.get('/', cookies=login_cookies())

        self.assertIn('/tupi/waterfall', response.text)

    def test_the_list_asks_the_hole_for_the_enabled_ones(self):
        # the filter is the one of the master, so a disabled repository does
        # not cross the network and the page does not filter in python
        listed = AsyncMock(return_value=[])

        with patch.object(RepositoryInterface, 'list', listed):
            self.get('/', cookies=login_cookies())

        self.assertEqual({'enabled': True}, listed.call_args[1])

    def test_list_empty(self):
        with self._list([]):
            response = self.get('/', cookies=login_cookies())

        self.assertEqual(200, response.status_code)
        self.assertIn('You have no enabled repositories.', response.text)
        self.assertIn('0 enabled', response.text)


class LocaleTest(BaseViewTest):

    def test_without_session_goes_to_login(self):
        response = self.get('/locale/pt_BR?next=/repos')

        self.assertEqual(303, response.status_code)
        self.assertEqual('/login', response.headers['location'])
        self.assertNotIn('set-cookie', response.headers)

    def test_set_locale(self):
        response = self.get('/locale/pt_BR?next=/repos',
                            cookies=login_cookies())

        self.assertEqual(303, response.status_code)
        self.assertEqual('/repos', response.headers['location'])
        self.assertIn('ui_locale=pt_BR', response.headers['set-cookie'])

    def test_set_locale_without_next(self):
        response = self.get('/locale/pt_BR', cookies=login_cookies())

        self.assertEqual('/', response.headers['location'])

    def test_next_cannot_leave_the_host(self):
        for url in ('/locale/pt_BR?next=//evil.com',
                    '/locale/pt_BR?next=http://evil.com'):
            response = self.get(url, cookies=login_cookies())

            self.assertEqual('/', response.headers['location'])

    def test_unknown_locale(self):
        response = self.get('/locale/xx_XX', cookies=login_cookies())

        self.assertEqual(404, response.status_code)


class StaticTest(BaseViewTest):

    def test_urls_have_no_scheme(self):
        # the tls ends at the proxy, so a full url would be http and the
        # browser would block the css, js and fonts as mixed content
        response = self.get('/login')

        self.assertIn('href="//testserver/static/style.css"', response.text)
        self.assertNotIn('http://testserver/static', response.text)
        self.assertIn('href="//testserver/login"', response.text)

    def test_css(self):
        response = self.get('/static/style.css')

        self.assertEqual(200, response.status_code)
        self.assertIn('data-status', response.text)

    def test_the_build_block_keeps_its_colour_in_every_state(self):
        # `a:visited` and `a:hover` carry a heavier selector than `.wf-build`,
        # so a build already visited was painted with the link colour and the
        # text of the block changed colour on hover
        css = self.get('/static/style.css').text
        rule = css[css.index('a.wf-build,'):]
        rule = rule[:rule.index('}')]

        self.assertIn('a.wf-build:visited', rule)
        self.assertIn('a.wf-build:hover', rule)
        self.assertIn('color: var(--status-block-fg, var(--status-fg))', rule)
        self.assertNotIn('var(--link', rule)

    def test_the_head_of_a_repository_page_does_not_animate(self):
        # settings and notifications share the head, so the transition keeps
        # it still instead of sliding it with the content. The old snapshot
        # is hidden: frozen, the two heads would be painted one over the
        # other and their heights differ
        css = self.get('/static/style.css').text
        frozen = css[css.index('::view-transition-group(repo-head),'):]
        frozen = frozen[:frozen.index('}')]

        self.assertIn('::view-transition-new(repo-head)', frozen)
        self.assertIn('animation: none', frozen)
        self.assertIn('::view-transition-old(repo-head) { display: none; }',
                      css)

    def test_the_content_of_a_repository_page_fades(self):
        # the head stays and the block below it crossfades between settings
        # and notifications. No animation rule of its own besides the
        # duration: the fade is the default one of the browser
        css = self.get('/static/style.css').text
        rule = css[css.index('::view-transition-group(repo-content),'):]
        rule = rule[:rule.index('}')]

        self.assertIn('::view-transition-old(repo-content)', rule)
        self.assertIn('::view-transition-new(repo-content)', rule)
        self.assertIn('animation-duration: 0.22s', rule)
        self.assertNotIn('animation: none', rule)
        self.assertIn('.repo-content { view-transition-name: repo-content; }',
                      css)

    def test_the_transition_does_not_take_the_pointer(self):
        # the pseudo tree of a view transition lives on the top layer, and a
        # click on the first 0.22s of a navigation was lost on it
        css = self.get('/static/style.css').text
        rule = css[css.index('::view-transition,\n'):]
        rule = rule[:rule.index('}')]

        self.assertIn('::view-transition-group(*)', rule)
        self.assertIn('::view-transition-old(*)', rule)
        self.assertIn('::view-transition-new(*)', rule)
        self.assertIn('pointer-events: none', rule)

    def test_the_page_preloads_the_fonts(self):
        # without the preload the browser only asks for the font after
        # parsing the css, which is too late for the snapshot of a view
        # transition
        response = self.get('/login')

        for name in ('S6uyw4BMUTPHjx4wXg.woff2',
                     'S6u9w4BMUTPHh6UVSwiPGQ.woff2',
                     'BngMUXZYTXPIvIBgJJSb6ufN5qU.woff2'):
            self.assertIn('rel="preload" as="font"', response.text)
            self.assertIn('/static/fonts/{}'.format(name), response.text)

        self.assertIn('crossorigin', response.text)

    def test_every_script_exists(self):
        # a renamed file only shows up as missing behaviour in the browser
        for script in templating.SCRIPTS:
            response = self.get('/static/{}'.format(script))

            self.assertEqual(200, response.status_code, script)

    def test_the_page_loads_the_scripts(self):
        response = self.get('/login')

        for script in templating.SCRIPTS:
            self.assertIn('/static/{}'.format(script), response.text)

        self.assertNotIn('app.js', response.text)

    def test_the_scripts_of_the_page_are_marked(self):
        # the shim of the navigation swaps the body and a script inserted
        # that way does not run, so these are the ones it runs again. It also
        # runs the inline script of the labels, which is why it is the first
        response = self.get('/login')

        marked = re.findall(r'<script src="[^"]*/(js/[^"]+\.js)" data-page>',
                            response.text)
        self.assertEqual(list(templating.PAGE_SCRIPTS), marked)
        self.assertIn('<script data-page>', response.text)

    def test_the_global_scripts_are_not_marked(self):
        # they listen on the document, which survives the swap. Running them
        # again would double every handler they registered
        response = self.get('/login')

        for script in templating.SCRIPTS:
            if script in templating.PAGE_SCRIPTS:
                continue

            self.assertNotIn('{}" data-page'.format(script), response.text)

    def test_spec_runner_scripts_exist(self):
        # the runner lists files by hand, so a renamed spec only shows up as
        # a 404 in a browser console
        page = (JS_DIR / 'SpecRunner.html').read_text()
        sources = re.findall(r'<script src="([^"]+)"', page)

        self.assertTrue(sources, 'no script tags in SpecRunner.html')
        for source in sources:
            self.assertTrue((JS_DIR / source).exists(), source)

    def test_spec_runner_loads_the_specs(self):
        page = (JS_DIR / 'SpecRunner.html').read_text()

        for spec in sorted(JS_DIR.glob('*.spec.js')):
            self.assertIn(spec.name, page)

    def test_spec_runner_has_the_jasmine_bundle(self):
        page = (JS_DIR / 'SpecRunner.html').read_text()
        library = JS_DIR / 'lib' / 'jasmine-7.0.1'

        self.assertIn('lib/jasmine-7.0.1/jasmine.js', page)
        self.assertIn('lib/jasmine-7.0.1/jasmine-html.js', page)
        self.assertIn('lib/jasmine-7.0.1/boot.js', page)
        for name in ('jasmine.js', 'jasmine-html.js', 'boot.js',
                     'jasmine.css'):
            self.assertTrue((library / name).exists(), name)

    def test_navigation_comes_last(self):
        # it reads ev.defaultPrevented, and document listeners run in the
        # order they were registered
        response = self.get('/login')

        self.assertTrue(response.text.index('js/navigation.js') >
                        response.text.index('js/actions.js'))
        self.assertEqual('js/navigation.js', templating.SCRIPTS[-1])
