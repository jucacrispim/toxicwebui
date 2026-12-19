# -*- coding: utf-8 -*-
# Copyright 2023, 2024 Juca Crispim <juca@poraodojuca.net>

# This file is part of toxicbuild.

# toxicbuild is free software: you can redistribute it and/or modify
# it under the terms of the GNU Affero General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.

# toxicbuild is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.

# You should have received a copy of the GNU Affero General Public License
# along with toxicbuild. If not, see <http://www.gnu.org/licenses/>.

"""The command line of the web ui.

``toxicwebui start`` runs the FastAPI ui. The old Tornado ui lives in
``toxicwebui.tornado_cmds``.
"""

import importlib.resources
import os
import shutil
import signal
import sys

from toxiccore.cmd import command, main
from toxiccore.utils import bcrypt, changedir

from toxicwebui import create_settings

LOGFILE = './toxicui.log'
DEFAULT_PORT = 8889
DEFAULT_HOST = '127.0.0.1'


@command
def start(workdir, daemonize=False, stdout=LOGFILE, stderr=LOGFILE,
          pidfile=None, loglevel='info', conffile=None, host=DEFAULT_HOST,
          port=None):
    """Start the web interface.

    :param workdir: Work directory for the server.
    :param --daemonize: Run as daemon. Defaults to False
    :param --stdout: stdout path. Defaults to ./toxicui.log
    :param --stderr: stderr path. Defaults to ./toxicui.log
    :param --pidfile: pid file for the process. Only written when
      running as daemon.
    :param --loglevel: Level for logging messages. Defaults to `info`.
    :param -c, --conffile: path to config file. It must be relative
      to the workdir. Defaults to None. If not conffile, will look
      for a file called ``toxicwebui.conf`` inside ``workdir``
    :param --host: Host to listen on. Defaults to 127.0.0.1
    :param --port: Port to listen on. Defaults to the ``WEBUI_PORT``
      setting, then ``TORNADO_PORT``, then 8889
    """
    if not os.path.exists(workdir):
        print('Workdir `{}` does not exist'.format(workdir))
        sys.exit(1)

    workdir = os.path.abspath(workdir)

    with changedir(workdir):
        settings = _load_settings(workdir, conffile)
        port = _resolve_port(settings, port)
        pidfile = pidfile or _default_pidfile(workdir, port)

        print('Starting web ui on port {}'.format(port))

        if daemonize:
            _daemonize(stdout, stderr, pidfile)

        try:
            import uvicorn

            from toxicwebui.ui.app import create_app

            uvicorn.run(create_app(), host=host, port=port,
                        log_level=loglevel)
        finally:
            if daemonize and os.path.exists(pidfile):
                os.remove(pidfile)


@command
def stop(workdir, pidfile=None, conffile=None):
    """ Stops the web interface.

    :param workdir: Work directory for the ui to be killed.
    :param --pidfile: pid file for the process.
    :param -c, --conffile: path to config file. It must be relative
      to the workdir. Defaults to None.
    """
    if not os.path.exists(workdir):
        print('Workdir `{}` does not exist'.format(workdir))
        sys.exit(1)

    workdir = os.path.abspath(workdir)

    with changedir(workdir):
        settings = _load_settings(workdir, conffile)
        port = _resolve_port(settings)
        pidfile = pidfile or _default_pidfile(workdir, port)

        _kill_pidfile(pidfile)


@command
def restart(workdir, pidfile=None, loglevel='info'):
    """Restarts the web interface

    The instance of toxicweb in ``workdir`` will be restarted.
    :param workdir: Workdir for master to be killed.
    :param --pidfile: Name of the file to use as pidfile.
    :param --loglevel: Level for logging messages.
    """

    stop(workdir, pidfile=pidfile)
    start(workdir, pidfile=pidfile, daemonize=True, loglevel=loglevel)


@command
def create(root_dir, access_token='', output_token='', root_user_id='',
           cookie_secret=''):
    """ Create a new toxicweb project.

    :param root_dir: Root directory for toxicweb.
    :param --access-token: Access token to master's hole.
    :param --output-token: Access token to the notifications api.
    :param --root-user-id: The id for the root user of the system.
    :param --cookie-secret: Secret for secure cookies.
    """
    print('Creating root_dir {}'.format(root_dir))

    os.makedirs(root_dir)

    template_fname = 'toxicui.conf.tmpl'
    template_dir = importlib.resources.files(
        'toxicwebui').joinpath('templates')
    template_file = os.path.join(template_dir, template_fname)
    dest_file = os.path.join(root_dir, 'toxicwebui.conf')
    shutil.copyfile(template_file, dest_file)

    cookie_secret = cookie_secret or bcrypt.gensalt(8).decode()
    with open(dest_file, 'r') as fd:
        content = fd.read()

    content = content.replace('{{COOKIE_SECRET}}', cookie_secret)
    content = content.replace('{{HOLE_TOKEN}}', access_token)
    content = content.replace('{{NOTIFICATIONS_API_TOKEN}}', output_token)
    content = content.replace('{{ROOT_USER_ID}}', root_user_id)

    with open(dest_file, 'w') as fd:
        fd.write(content)

    print('Toxicui environment created for web ')
    return access_token


def _check_conffile(workdir, conffile):
    """Checks if the conffile is inside workdir."""

    absworkdir = os.path.abspath(workdir)
    absconffile = os.path.abspath(conffile)

    return absconffile.startswith(absworkdir)


def _load_settings(workdir, conffile):
    """Points the settings env var at the conf and returns the settings.

    The env var is what ``toxiccore.conf.Settings`` reads, so it goes in
    before ``create_settings``.
    """

    if conffile:
        conffile = os.path.join(workdir, conffile)
        if not _check_conffile(workdir, conffile):
            print('Config file must be inside workdir')
            sys.exit(1)
    else:
        conffile = os.path.join(workdir, 'toxicwebui.conf')

    os.environ['TOXICWEBUI_SETTINGS'] = conffile

    create_settings()

    from toxicwebui.ui.config import get_settings

    return get_settings()


def _resolve_port(settings, port=None):
    """Returns the port the ui should listen on.

    The command line wins over the conf. The conf gives ``WEBUI_PORT``, the
    new ui port, and falls back to ``TORNADO_PORT`` of the confs that came
    before the new ui.
    """

    if port:
        return int(port)

    for name in ('WEBUI_PORT', 'TORNADO_PORT'):
        value = getattr(settings, name, None)
        if value:
            return int(value)

    return DEFAULT_PORT


def _default_pidfile(workdir, port):
    """Returns the pidfile used when the command line does not give one."""

    return os.path.join(workdir, 'toxicui-{}.pid'.format(port))


def _write_pidfile(pidfile):
    with open(pidfile, 'w') as fd:
        fd.write(str(os.getpid()))


def _daemonize(stdout, stderr, pidfile):
    """Detaches the process from the terminal and writes its pid.

    Two forks: the first leaves the session, the second drops the session
    leader so the process can never get a controlling terminal back.
    """

    sys.stdout.flush()
    sys.stderr.flush()

    if os.fork():
        os._exit(0)

    os.setsid()

    if os.fork():
        os._exit(0)

    _redirect(stdout, stderr)
    _write_pidfile(pidfile)


def _redirect(stdout, stderr):
    """Points stdin at /dev/null and stdout/stderr at the log files."""

    for path, fd in ((stdout, 1), (stderr, 2)):
        out = open(path, 'a')
        os.dup2(out.fileno(), fd)
        out.close()

    devnull = open(os.devnull, 'r')
    os.dup2(devnull.fileno(), 0)
    devnull.close()


def _kill_pidfile(pidfile):
    """Kills the process named in the pidfile and removes the file."""

    pid = _read_pidfile(pidfile)

    if pid is None:
        print('No pidfile at `{}`'.format(pidfile))
        sys.exit(1)

    try:
        os.kill(pid, signal.SIGTERM)
    except ProcessLookupError:
        print('No process with pid {}'.format(pid))
        sys.exit(1)

    os.remove(pidfile)


def _read_pidfile(pidfile):
    """Reads the pid from the pidfile. Returns None when there is no file."""

    if not os.path.exists(pidfile):
        return None

    with open(pidfile) as fd:
        content = fd.read().strip()

    return int(content) if content else None


def _ask_thing(thing):
    response = input(thing)
    while not response:
        response = input(thing)

    return response


if __name__ == '__main__':
    main()
