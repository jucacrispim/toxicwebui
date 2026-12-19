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
import signal
import sys
import tempfile
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import MagicMock, patch

from toxicwebui import cmds


class ResolvePortTest(TestCase):

    def test_command_line_wins(self):
        settings = SimpleNamespace(WEBUI_PORT=9001, TORNADO_PORT=9002)

        self.assertEqual(9003, cmds._resolve_port(settings, 9003))

    def test_webui_port(self):
        settings = SimpleNamespace(WEBUI_PORT=9001, TORNADO_PORT=9002)

        self.assertEqual(9001, cmds._resolve_port(settings))

    def test_tornado_port_as_fallback(self):
        settings = SimpleNamespace(TORNADO_PORT=9002)

        self.assertEqual(9002, cmds._resolve_port(settings))

    def test_default_port(self):
        self.assertEqual(cmds.DEFAULT_PORT,
                         cmds._resolve_port(SimpleNamespace()))


class SettingsTest(TestCase):

    def test_check_conffile_inside_workdir(self):
        with tempfile.TemporaryDirectory() as workdir:
            conffile = os.path.join(workdir, 'toxicwebui.conf')
            self.assertTrue(cmds._check_conffile(workdir, conffile))

    def test_check_conffile_outside_workdir(self):
        with tempfile.TemporaryDirectory() as workdir:
            self.assertFalse(
                cmds._check_conffile(workdir, '/somewhere/else.conf'))

    def test_load_settings_points_the_env_var_at_the_conf(self):
        with tempfile.TemporaryDirectory() as workdir:
            settings = MagicMock()

            with patch.dict(os.environ, {}, clear=True), \
                    patch.object(cmds, 'create_settings'), \
                    patch('toxicwebui.ui.config.get_settings',
                          return_value=settings):
                returned = cmds._load_settings(workdir, 'toxicwebui.conf')
                envvar = os.environ['TOXICWEBUI_SETTINGS']

            self.assertIs(settings, returned)
            self.assertEqual(os.path.join(workdir, 'toxicwebui.conf'),
                             envvar)

    def test_load_settings_refuses_conffile_outside_workdir(self):
        with tempfile.TemporaryDirectory() as workdir:
            with self.assertRaises(SystemExit):
                cmds._load_settings(workdir, '/somewhere/else.conf')


class PidfileTest(TestCase):

    def test_default_pidfile_carries_the_port(self):
        self.assertEqual('/work/toxicui-8889.pid',
                         cmds._default_pidfile('/work', 8889))

    def test_read_pidfile_without_file(self):
        with tempfile.TemporaryDirectory() as workdir:
            pidfile = os.path.join(workdir, 'missing.pid')
            self.assertIsNone(cmds._read_pidfile(pidfile))

    def test_read_pidfile_with_empty_file(self):
        with tempfile.TemporaryDirectory() as workdir:
            pidfile = os.path.join(workdir, 'empty.pid')
            with open(pidfile, 'w') as fd:
                fd.write('')

            self.assertIsNone(cmds._read_pidfile(pidfile))

    def test_read_pidfile(self):
        with tempfile.NamedTemporaryFile('w') as fd:
            fd.write('1234')
            fd.flush()
            self.assertEqual(1234, cmds._read_pidfile(fd.name))

    def test_kill_pidfile_kills_and_removes_the_file(self):
        with tempfile.NamedTemporaryFile('w') as fd:
            fd.write('1234')
            fd.flush()

            with patch.object(cmds.os, 'kill') as fake_kill:
                cmds._kill_pidfile(fd.name)

            fake_kill.assert_called_once_with(1234, signal.SIGTERM)
            self.assertFalse(os.path.exists(fd.name))

    def test_kill_pidfile_without_file(self):
        with tempfile.TemporaryDirectory() as workdir:
            pidfile = os.path.join(workdir, 'missing.pid')

            with self.assertRaises(SystemExit):
                cmds._kill_pidfile(pidfile)

    def test_kill_pidfile_with_stale_pid(self):
        with tempfile.NamedTemporaryFile('w') as fd:
            fd.write('1234')
            fd.flush()

            with patch.object(cmds.os, 'kill',
                              side_effect=ProcessLookupError):
                with self.assertRaises(SystemExit):
                    cmds._kill_pidfile(fd.name)

    def test_write_pidfile_writes_the_own_pid(self):
        with tempfile.TemporaryDirectory() as workdir:
            pidfile = os.path.join(workdir, 'toxicui.pid')
            cmds._write_pidfile(pidfile)

            self.assertEqual(str(os.getpid()),
                             open(pidfile).read())


class StartTest(TestCase):

    def setUp(self):
        super().setUp()
        self.uvicorn = MagicMock()
        patcher = patch.dict(sys.modules, {'uvicorn': self.uvicorn})
        patcher.start()
        self.addCleanup(patcher.stop)

        self.workdir = tempfile.TemporaryDirectory()
        self.addCleanup(self.workdir.cleanup)
        self.settings = SimpleNamespace(WEBUI_PORT=9001)

    def _run(self, **kwargs):
        with patch.object(cmds, '_load_settings',
                          return_value=self.settings), \
                patch('toxicwebui.ui.app.create_app',
                      return_value='the app'):
            cmds.start(self.workdir.name, **kwargs)

    def test_start_without_workdir(self):
        with self.assertRaises(SystemExit):
            cmds.start('/no/such/dir')

    def test_start_runs_uvicorn_on_the_conf_port(self):
        self._run()

        args, kwargs = self.uvicorn.run.call_args
        self.assertEqual('the app', args[0])
        self.assertEqual(cmds.DEFAULT_HOST, kwargs['host'])
        self.assertEqual(9001, kwargs['port'])
        self.assertEqual('info', kwargs['log_level'])

    def test_start_with_given_port(self):
        self._run(port=9005)

        self.assertEqual(9005, self.uvicorn.run.call_args[1]['port'])

    def test_start_not_daemonized_does_not_touch_the_pidfile(self):
        seen = []
        self.uvicorn.run.side_effect = lambda *a, **kw: seen.append(
            os.path.exists(os.path.join(self.workdir.name,
                                        'toxicui-9001.pid')))

        self._run()

        self.assertEqual([False], seen)
        self.assertFalse(
            os.path.exists(os.path.join(self.workdir.name,
                                        'toxicui-9001.pid')))

    def test_start_daemonized_lets_daemonize_write_the_pidfile(self):
        with patch.object(cmds, '_daemonize') as fake_daemonize:
            self._run(daemonize=True, stdout='out.log', stderr='err.log')

        fake_daemonize.assert_called_once_with(
            'out.log', 'err.log',
            os.path.join(self.workdir.name, 'toxicui-9001.pid'))


class StopTest(TestCase):

    def test_stop_kills_the_pid_of_the_pidfile(self):
        with tempfile.TemporaryDirectory() as workdir:
            pidfile = os.path.join(workdir, 'toxicui.pid')
            with open(pidfile, 'w') as fd:
                fd.write('1234')

            with patch.object(cmds, '_load_settings',
                              return_value=SimpleNamespace(WEBUI_PORT=9001)), \
                    patch.object(cmds.os, 'kill') as fake_kill:
                cmds.stop(workdir, pidfile=pidfile)

            fake_kill.assert_called_once_with(1234, signal.SIGTERM)
            self.assertFalse(os.path.exists(pidfile))


class RestartTest(TestCase):

    def test_restart_stops_and_starts_daemonized(self):
        with patch.object(cmds, 'stop') as fake_stop, \
                patch.object(cmds, 'start') as fake_start:
            cmds.restart('/work', pidfile='/work/ui.pid', loglevel='debug')

        fake_stop.assert_called_once_with('/work', pidfile='/work/ui.pid')
        fake_start.assert_called_once_with('/work', pidfile='/work/ui.pid',
                                           daemonize=True, loglevel='debug')
