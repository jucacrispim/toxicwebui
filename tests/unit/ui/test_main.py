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

import runpy
import sys
from unittest import TestCase
from unittest.mock import MagicMock, patch

from toxicwebui.ui import __main__ as ui_main


class ParseArgsTest(TestCase):

    def test_defaults(self):
        args = ui_main.parse_args([])

        self.assertEqual('127.0.0.1', args.host)
        self.assertEqual(8889, args.port)
        self.assertFalse(args.reload)

    def test_given_values(self):
        args = ui_main.parse_args(['--host', '0.0.0.0', '--port', '9000',
                                   '--reload'])

        self.assertEqual('0.0.0.0', args.host)
        self.assertEqual(9000, args.port)
        self.assertTrue(args.reload)


class MainTest(TestCase):

    def setUp(self):
        super().setUp()
        self.uvicorn = MagicMock()
        patcher = patch.dict(sys.modules, {'uvicorn': self.uvicorn})
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_main(self):
        ui_main.main(['--port', '9000'])

        args, kwargs = self.uvicorn.run.call_args
        self.assertEqual(9000, kwargs['port'])
        self.assertIsNotNone(args[0])

    def test_main_with_reload(self):
        ui_main.main(['--reload'])

        self.uvicorn.run.assert_called_once_with(
            'toxicwebui.ui.app:create_app', factory=True,
            host='127.0.0.1', port=8889, reload=True)

    def test_python_m(self):
        argv = ['toxicwebui.ui', '--port', '9001']

        with patch.object(sys, 'argv', argv):
            runpy.run_module('toxicwebui.ui', run_name='__main__')

        self.assertEqual(9001, self.uvicorn.run.call_args[1]['port'])
