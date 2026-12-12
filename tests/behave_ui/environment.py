# -*- coding: utf-8 -*-
# Behave hooks of the new ui suite.
#
# The daemons come from tests/functional, the same ones the other suites
# use. The ui does not: `python -m toxicwebui.ui` is a plain FastAPI server
# with no daemonize flag, so it runs as a child process of the runner and
# binds a port nobody else has.

import asyncio
import os
import socket
import subprocess
import time

from toxiccore.utils import bcrypt_string

# sets the settings env vars, creates the settings module and connects the
# async mongo client used by the helpers below
from tests.functional import (  # noqa f401
    REPO_DIR, SOURCE_DIR, TEST_DATA_DIR, _get_webui_python, drop_test_data,
    start_master, start_notifications, start_poller, start_secrets,
    start_slave, stop_master, stop_notifications, stop_poller, stop_secrets,
    stop_slave)

from toxiccommon.interfaces import (  # noqa f401
    BaseInterface, RepositoryInterface, SlaveInterface)
from toxicwebui.ui.config import get_settings

from tests import loop as _loop
from tests import ports

asyncio.set_event_loop(_loop)

from tests.behave_ui import UiBrowser  # noqa f402

settings = get_settings()

UI_HOST = ports.HOST

# the child process of the ui, filled by start_ui and emptied by stop_ui
UI = {'proc': None, 'log': None, 'port': None, 'url': None}


class Requester:
    """A minimal requester for the interfaces. The master identifies the
    user through its ``id`` (the same way the ui does when talking to the
    master through the hole)."""

    def __init__(self, id, email='someguy@bla.com'):
        self.id = id
        self.email = email


async def get_db():
    from mongomotor.connection import get_connection
    conn = get_connection()
    return conn[os.environ.get('DBNAME', 'toxicnotifications-test')]


async def create_user(context):
    """Creates the ``someguy`` user directly in the master database and
    stores a lightweight requester in the context."""

    import bcrypt
    from bson.objectid import ObjectId

    db = await get_db()
    coll = db['user']
    password = bcrypt_string('123', bcrypt.gensalt(8))
    user_id = ObjectId()
    await coll.insert_one({
        '_id': user_id,
        'email': 'someguy@bla.com',
        'username': 'someguy',
        'password': password,
        'is_superuser': True,
        'allowed_actions': ['add_user', 'add_repo', 'add_slave',
                            'remove_user', 'remove_repo', 'remove_slave'],
        'organizations': [],
        'member_of': [],
    })
    context.user = Requester(user_id)


async def del_user(context):
    db = await get_db()
    await db['user'].delete_many({'username': 'someguy'})


async def create_slave(context):
    """Creates a slave to be used in repo tests"""

    await SlaveInterface.add(
        context.user, name='repo-slave', host=settings.TEST_SLAVE_HOST,
        owner=context.user,
        port=ports.PORTS['slave'],
        token='123',
        use_ssl=True,
        validate_cert=False)


async def del_slave(context):
    """Deletes the slaves created in the tests"""

    db = await get_db()
    await db['slave'].delete_many({})


async def create_repo(context):
    """Creates a new repo to be used in tests"""

    repo = await RepositoryInterface.add(
        context.user,
        name='repo-bla', update_seconds=1,
        owner=context.user,
        vcs_type='git', url=REPO_DIR,
        slaves=['repo-slave'])

    await repo.add_branch('master', False)


async def del_repo(context):
    """Deletes the repositories created in tests."""

    db = await get_db()
    await db['repository'].delete_many({})


def wait_port(port, timeout=30):
    """Waits until something accepts a connection on ``port``."""

    deadline = time.time() + timeout
    while time.time() < deadline:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.settimeout(0.2)
            try:
                sock.connect((UI_HOST, port))
            except OSError:
                time.sleep(0.2)
            else:
                return True

    raise RuntimeError('the ui did not answer on port {} in {} seconds'
                       .format(port, timeout))


def start_ui():
    """Starts the new ui in a child process and returns its url."""

    port = ports.free_port()
    UI['port'] = port
    UI['url'] = 'http://{}:{}/'.format(UI_HOST, port)

    log_path = os.path.join(TEST_DATA_DIR, 'toxicui-new.log')
    UI['log'] = open(log_path, 'w')

    env = dict(os.environ)
    env['PYTHONPATH'] = SOURCE_DIR

    cmd = [_get_webui_python(), '-m', 'toxicwebui.ui',
           '--host', UI_HOST, '--port', str(port)]
    UI['proc'] = subprocess.Popen(cmd, cwd=SOURCE_DIR, env=env,
                                  stdout=UI['log'],
                                  stderr=subprocess.STDOUT)

    wait_port(port)
    return UI['url']


def stop_ui():
    """Stops the ui process and closes its log."""

    proc = UI['proc']
    if proc is not None and proc.poll() is None:
        proc.terminate()
        try:
            proc.wait(10)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(10)

    if UI['log'] is not None:
        UI['log'].close()

    UI.update(proc=None, log=None, port=None, url=None)


def before_all(context):
    # the ports are picked per run, so the log says which ones this run uses
    print(ports.describe())

    if not os.environ.get('TEST_DOCKER_IMAGES'):
        # a suite that reuses the database of a previous run finds two
        # users, and every query that expects one blows up
        drop_test_data()

        start_slave()
        start_poller()
        start_notifications()
        start_secrets()
        start_master()

    context.ui_url = start_ui()
    context.browser = UiBrowser()

    _loop.run_until_complete(create_user(context))


def before_feature(context, feature):
    """Creates the slave and the repository every feature here needs."""

    async def create(context):
        await create_slave(context)
        await create_repo(context)

    _loop.run_until_complete(create(context))


def after_feature(context, feature):
    async def delete(context):
        await del_slave(context)
        await del_repo(context)

    _loop.run_until_complete(delete(context))


def after_all(context):
    stop_ui()

    if not os.environ.get('TEST_DOCKER_IMAGES'):
        stop_notifications()
        stop_secrets()
        stop_poller()
        stop_master()
        stop_slave()

    _loop.run_until_complete(del_user(context))

    context.browser.quit()
