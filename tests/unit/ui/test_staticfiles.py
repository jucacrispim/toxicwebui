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

import os
import shutil
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from fastapi.testclient import TestClient

from toxicwebui.ui import app as app_module
from toxicwebui.ui import templating
from toxicwebui.ui.staticfiles import ThemeStaticFiles


class ThemeStaticFilesTest(TestCase):

    def setUp(self):
        super().setUp()
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, str(self.tmp), True)

    def test_directories(self):
        served = ThemeStaticFiles([self.tmp, templating.STATIC_DIR])

        self.assertEqual([os.fspath(self.tmp),
                          os.fspath(templating.STATIC_DIR)], served.dirs)
        self.assertEqual(served.dirs, served.get_directories())
        self.assertEqual(os.fspath(self.tmp), served.directory)

    def test_missing_directory_is_not_an_error(self):
        served = ThemeStaticFiles([self.tmp / 'nope'])

        self.assertEqual([os.fspath(self.tmp / 'nope')], served.dirs)


class StaticTest(TestCase):

    def setUp(self):
        super().setUp()
        self.theme = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, str(self.theme), True)
        (self.theme / 'style.css').write_text('theme css')

        settings = SimpleNamespace(TEMPLATE_DIRS=[self.theme],
                                   STATIC_DIRS=[self.theme])

        for module in (templating, app_module):
            patcher = patch.object(module, 'get_settings', lambda: settings)
            patcher.start()
            self.addCleanup(patcher.stop)

        self.client = TestClient(app_module.create_app(),
                                 follow_redirects=False)

    def get(self, path):
        return self.client.get(path)

    def test_theme_file_wins(self):
        response = self.get('/static/style.css')

        self.assertEqual(200, response.status_code)
        self.assertEqual('theme css', response.text)

    def test_package_file_is_the_fallback(self):
        response = self.get('/static/sprite.svg')

        self.assertEqual(200, response.status_code)
        self.assertIn('<symbol', response.text)

    def test_missing_file(self):
        response = self.get('/static/nope.css')

        self.assertEqual(404, response.status_code)
