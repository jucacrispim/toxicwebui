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

import shutil
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

from toxiccommon.interfaces import RepositoryInterface
from toxicwebui.ui import app as app_module
from toxicwebui.ui import session, templating
from toxicwebui.ui.config import get_cookie_secret


def make_user():
    return SimpleNamespace(id='5b7a125d0f0f15440f7256dd',
                           email='root@toxicbuild.local', username='root')


def login_cookies():
    value = session.encode(session.encode_user(make_user()),
                           get_cookie_secret())
    return {session.COOKIE_NAME: value}


class TemplateDirsTest(TestCase):

    def _dirs(self, **settings):
        with patch.object(templating, 'get_settings',
                          lambda: SimpleNamespace(**settings)):
            return templating.template_dirs()

    def test_without_the_setting(self):
        self.assertEqual([templating.TEMPLATE_DIR], self._dirs())

    def test_setting_is_none(self):
        self.assertEqual([templating.TEMPLATE_DIR], self._dirs(
            TEMPLATE_DIRS=None))

    def test_theme_comes_first(self):
        returned = self._dirs(TEMPLATE_DIRS=['/a/theme'])

        self.assertEqual([Path('/a/theme'), templating.TEMPLATE_DIR],
                         returned)

    def test_package_is_not_added_twice(self):
        returned = self._dirs(TEMPLATE_DIRS=['/a/theme',
                                             templating.TEMPLATE_DIR])

        self.assertEqual([Path('/a/theme'), templating.TEMPLATE_DIR],
                         returned)

    def test_repeated_directory_is_dropped(self):
        returned = self._dirs(TEMPLATE_DIRS=['/a/theme', '/a/theme'])

        self.assertEqual([Path('/a/theme'), templating.TEMPLATE_DIR],
                         returned)

    def test_path_objects_are_accepted(self):
        returned = self._dirs(TEMPLATE_DIRS=[Path('/a/theme')])

        self.assertEqual(Path('/a/theme'), returned[0])


class StaticDirsTest(TestCase):

    def _dirs(self, **settings):
        with patch.object(templating, 'get_settings',
                          lambda: SimpleNamespace(**settings)):
            return templating.static_dirs()

    def test_without_the_setting(self):
        self.assertEqual([templating.STATIC_DIR], self._dirs())

    def test_setting_is_none(self):
        self.assertEqual([templating.STATIC_DIR], self._dirs(
            STATIC_DIRS=None))

    def test_theme_comes_first(self):
        returned = self._dirs(STATIC_DIRS=['/a/theme'])

        self.assertEqual([Path('/a/theme'), templating.STATIC_DIR], returned)

    def test_package_is_not_added_twice(self):
        returned = self._dirs(STATIC_DIRS=[templating.STATIC_DIR])

        self.assertEqual([templating.STATIC_DIR], returned)


class BuildTest(TestCase):

    def setUp(self):
        super().setUp()
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, str(self.tmp), True)

    def write(self, name, content):
        path = self.tmp / name
        path.write_text(content)
        return path

    def test_theme_template_wins(self):
        self.write('base.html', 'theme base')
        env = templating.build([self.tmp, templating.TEMPLATE_DIR])

        template = env.get_template('base.html')

        self.assertEqual('theme base', template.render())

    def test_package_template_is_the_fallback(self):
        env = templating.build([self.tmp, templating.TEMPLATE_DIR])

        template = env.get_template('repos.html')

        self.assertTrue(template.filename.startswith(
            str(templating.TEMPLATE_DIR)))

    def test_globals_are_registered(self):
        env = templating.build([templating.TEMPLATE_DIR]).env

        self.assertIn('icon', env.globals)
        self.assertIn('static_url', env.globals)
        self.assertIn('transition_name', env.filters)


class ThemeTest(TestCase):

    """Renders a page with a theme that overrides only ``base.html``."""

    def setUp(self):
        super().setUp()
        self.theme = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, str(self.theme), True)
        self.settings = SimpleNamespace(
            TEMPLATE_DIRS=[self.theme],
            STATIC_DIRS=[templating.STATIC_DIR])

        # the global templates are rebuilt by create_app, so put the package
        # ones back when the test is over, after the patches are gone
        self.addCleanup(templating.setup)

        for module in (templating, app_module):
            patcher = patch.object(module, 'get_settings',
                                   lambda: self.settings)
            patcher.start()
            self.addCleanup(patcher.stop)

    def create_client(self):
        return TestClient(app_module.create_app(), follow_redirects=False)

    def test_partial_override(self):
        (self.theme / 'base.html').write_text(
            '<!DOCTYPE html><html><body>THEME'
            '{% block body %}{% endblock %}</body></html>')

        with patch.object(RepositoryInterface, 'list',
                          AsyncMock(return_value=[])):
            response = self.create_client().get('/', cookies=login_cookies())

        self.assertEqual(200, response.status_code)
        self.assertIn('THEME', response.text)
        self.assertIn('No repository yet.', response.text)

    def test_setup_reads_the_setting(self):
        (self.theme / 'base.html').write_text('theme base')

        returned = templating.setup()

        self.assertIs(returned, templating.templates)
        self.assertEqual('theme base', returned.get_template(
            'base.html').render())
