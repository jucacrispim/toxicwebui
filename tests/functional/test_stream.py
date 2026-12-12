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

"""Functional tests of the ui stream.

The webui asks the master for a queue and consumes it from the broker. Here
we plug a :class:`~toxicwebui.connectors.StreamConnector` the same way the
handlers do and check that the events arrive.

The repository is created, cloned and built once for the whole class. Doing
it in ``setUp`` costs one clone and one automatic buildset per test, which is
what made this file take three minutes in CI.

The tests need the slave, the secrets, the poller, the master and the broker
running. ``setUpModule`` starts them.
"""

import asyncio
import os
import shutil
import subprocess
import tempfile
from unittest import TestCase

from toxiccommon.interfaces import (BaseInterface, RepositoryInterface,
                                    SlaveInterface, UserInterface)

from toxicwebui import settings
from toxicwebui.connectors import StreamConnector

from tests import TEST_DATA_DIR, async_test, ports
from tests.functional import (REPO_DIR, create_root_user, drop_test_data,
                              start_master, start_poller, start_secrets,
                              start_slave, stop_master, stop_poller,
                              stop_secrets, stop_slave)

BaseInterface.settings = settings

CLONE_TIMEOUT = int(os.environ.get('FUNCTESTS_CLONE_TIMEOUT', 120))
BUILD_TIMEOUT = int(os.environ.get('FUNCTESTS_BUILD_TIMEOUT', 180))
EVENT_TIMEOUT = int(os.environ.get('FUNCTESTS_EVENT_TIMEOUT', 60))
STEP = 0.1

LOG_FILES = ('toxicmaster.log', 'toxicslave.log', 'toxicpoller.log')
LOG_TAIL_LINES = 40


def _log_tail():
    """Returns the end of the daemons logs to explain a timeout.

    A functional test that fails on a timeout says nothing about why, and
    the logs of the processes are the only place where the reason is. It
    returns an empty string when the logs are not there.
    """

    out = []
    for name in LOG_FILES:
        path = os.path.join(TEST_DATA_DIR, name)
        if not os.path.exists(path):
            continue
        with open(path, errors='replace') as f:
            lines = f.readlines()[-LOG_TAIL_LINES:]
        out.append('\n--- {} ---\n{}'.format(name, ''.join(lines)))

    return ''.join(out)


def setUpModule():
    start_slave()
    start_secrets()
    start_poller()
    start_master()


def tearDownModule():
    stop_poller()
    stop_master()
    stop_secrets()
    stop_slave()


async def plug(user, repo_id, events, received):
    """Plugs a StreamConnector and waits until it is consuming.

    Returns the instance and the callback plugged, so the test can unplug
    them. Waiting here is what makes the test deterministic: the queue is
    bound to the exchange when ``_connect`` returns.
    """

    def callback(sender, **body):
        received.append(body)

    inst = await StreamConnector.plug(user, repo_id, events, callback)

    ticks = int(EVENT_TIMEOUT / STEP)
    while not inst._connected and ticks > 0:
        await asyncio.sleep(STEP)
        ticks -= 1

    assert inst._connected, 'the connector did not connect'
    return inst, callback


def _events(received):
    return [body.get('event_type') for body in received]


async def wait_event(received, predicate, timeout=EVENT_TIMEOUT):
    """Waits until an event that satisfies ``predicate`` arrives."""

    ticks = int(timeout / STEP)
    while ticks > 0:
        for body in list(received):
            if predicate(body):
                return body
        await asyncio.sleep(STEP)
        ticks -= 1

    assert False, 'event did not arrive. Received {}'.format(
        _events(received))


async def wait_build(received, start=0, timeout=EVENT_TIMEOUT):
    """Waits for a build that started and finished after ``start``.

    The repository starts a buildset as soon as the poller finds the code,
    so the first ``build_finished`` may belong to that build. A build only
    counts when its ``build_started`` was seen here.
    """

    started = set()
    ticks = int(timeout / STEP)

    while ticks > 0:
        for body in list(received[start:]):
            event = body.get('event_type')
            if event == 'build_started':
                started.add(body.get('uuid'))
            elif (event == 'build_finished'
                  and body.get('uuid') in started):
                return body
        await asyncio.sleep(STEP)
        ticks -= 1

    assert False, 'no build finished here. Received {}'.format(
        _events(received[start:]))


class UiStreamTest(TestCase):

    """Checks that the events of a repository reach a plugged stream."""

    repo_dir = None
    plugged = []

    @classmethod
    @async_test
    async def setUpClass(cls):
        super().setUpClass()
        drop_test_data()
        await create_root_user()

        await UserInterface.add('a@a.com', 'a', '123',
                                ['add_user', 'add_repo', 'add_slave'])
        cls.user = await UserInterface.authenticate('a@a.com', '123')

        await SlaveInterface.add(
            cls.user, name='repo-slave', host='localhost',
            port=ports.PORTS['slave'],
            token='123', owner=cls.user, use_ssl=True, validate_cert=False)

        cls.plugged = []
        cls.received = []

        # the account stream is plugged before the repository exists,
        # otherwise repo_added is published before the queue is bound
        await cls._plug(None, ['repo_added'], cls.received)

        cls.repo = await cls._create_repo('test-repo', REPO_DIR)
        await cls._plug(str(cls.repo.id),
                        ['build_started', 'build_finished',
                         'step_output_info'], cls.received)

        await cls._wait_clone(cls.repo)

        # everything from here on belongs to the build this class starts
        cls.build_start = len(cls.received)
        await cls._start_build(cls.repo)
        await wait_build(cls.received, cls.build_start, timeout=BUILD_TIMEOUT)

    @classmethod
    @async_test
    async def tearDownClass(cls):
        for inst, callback, repo_id in cls.plugged:
            try:
                StreamConnector.unplug(cls.user, repo_id, inst.events,
                                       callback)
            except Exception:
                pass

        # the cancelled consumers close their channels here, while the loop
        # is still alive
        await asyncio.sleep(0.2)

        if cls.repo_dir:
            shutil.rmtree(cls.repo_dir, ignore_errors=True)

        drop_test_data()
        super().tearDownClass()

    @classmethod
    async def _create_repo(cls, name, url, update_seconds=1):
        repo = await RepositoryInterface.add(
            cls.user, name=name, url=url, owner=cls.user, vcs_type='git',
            update_seconds=update_seconds, slaves=['repo-slave'])

        await repo.add_branch('master', True)
        return repo

    @classmethod
    async def _plug(cls, repo_id, events, received):
        inst, callback = await plug(cls.user, repo_id, events, received)
        cls.plugged.append((inst, callback, repo_id))
        return inst

    @classmethod
    async def _wait_clone(cls, repo):
        """Waits until the slave has the code of the repository.

        The check is on ``clone_status``, not on ``status``: ``status``
        reports the status of the last buildset once one finishes, so it
        leaves ``ready`` before the first buildset ends. ``last_buildset``
        is not a reliable test either, because an empty reference becomes
        an interface instance here, which is always truthy.
        """

        ticks = int(CLONE_TIMEOUT / STEP)
        current = None
        while ticks > 0:
            current = await RepositoryInterface.get(cls.user,
                                                    id=str(repo.id))
            if current.clone_status == 'clone-exception':
                assert False, 'the slave could not clone {}{}'.format(
                    repo.url, _log_tail())
            if current.clone_status == 'ready':
                return current
            await asyncio.sleep(STEP)
            ticks -= 1

        assert False, (
            'the repository was not cloned in {}s (clone_status={!r} '
            'status={!r}){}').format(CLONE_TIMEOUT,
                                     getattr(current, 'clone_status', None),
                                     getattr(current, 'status', None),
                                     _log_tail())

    @classmethod
    async def _start_build(cls, repo):
        """Starts a build, retrying while the poller creates the revision.

        The clone being ready does not mean the poller already created the
        revision of the branch, and ``start_build`` needs it.
        """

        ticks = int(CLONE_TIMEOUT / STEP)
        error = None
        while ticks > 0:
            try:
                await repo.start_build('master',
                                       builder_name_or_id='builder-1')
                return
            except Exception as e:
                error = e
            await asyncio.sleep(STEP)
            ticks -= 1

        assert False, 'could not start a build: {}{}'.format(
            error, _log_tail())

    @classmethod
    def _get_extra_repo_dir(cls):
        """Returns a directory with a copy of the test repository.

        The url of a repository is unique in the master, so the second
        repository of this class cannot point to ``REPO_DIR`` like the first
        one does.
        """

        if cls.repo_dir is None:
            cls.repo_dir = tempfile.mkdtemp(prefix='toxicwebui-stream-')

        dest = os.path.join(cls.repo_dir, 'repo')
        subprocess.check_call(['git', 'clone', '--quiet', REPO_DIR, dest])
        return dest

    @async_test
    async def test_repo_added_arrives_on_account_stream(self):
        """A repository created after the plug shows up in the account
        stream, which is where the repo list of the page is updated."""

        repo = await self._create_repo('other-repo',
                                       self._get_extra_repo_dir(),
                                       update_seconds=3600)

        body = await wait_event(
            self.received,
            lambda b: (b.get('event_type') == 'repo_added'
                       and str(b.get('id')) == str(repo.id)))
        self.assertEqual(str(body['id']), str(repo.id))

    @async_test
    async def test_build_events_arrive_on_repo_stream(self):
        """The build events of a repository arrive with the body expanded
        by the master."""

        body = await wait_build(self.received, self.build_start)
        self.assertTrue(body['uuid'])
        self.assertTrue(body['steps'])
        self.assertEqual(body['repository']['id'], str(self.repo.id))

    @async_test
    async def test_step_output_arrives_on_repo_stream(self):
        """The output of a step arrives in the stream of its repository.

        The stream asks for ``step_output_info``, the name the master
        publishes. Asking for the name of the signal (``step_output_arrived``)
        left the page without output."""

        body = await wait_event(
            self.received,
            lambda b: (b.get('event_type') == 'step_output_info'
                       and b.get('output')))
        self.assertEqual(body['build']['repository']['id'], str(self.repo.id))
