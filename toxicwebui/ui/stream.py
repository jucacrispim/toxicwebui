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

"""The broker stream, forwarded to one browser tab.

:class:`toxicwebui.connectors.StreamConnector` already consumes the events
of a repository and announces them through a blinker signal. This module
turns that signal into a queue that a websocket can read, and keeps one
subscription per repository no matter how many tabs are open.
"""

import asyncio

from starlette.websockets import WebSocketDisconnect

from toxiccommon.exceptions import NotEnoughPerms, RepositoryDoesNotExist
from toxiccommon.interfaces import RepositoryInterface
from toxicwebui.utils import timing, timing_start

EVENTS = ('buildset_added', 'buildset_started', 'buildset_finished',
          'build_started', 'build_preparing', 'build_finished',
          'build_cancelled', 'step_started', 'step_finished')

# the page of a build also wants the output of the steps. It is a separate
# subscription because the output is a message per chunk of the log, and the
# waterfall has nothing to do with it
BUILD_EVENTS = EVENTS + ('step_output_info',)

# the two events that move the status of a repository. A page that watches
# the whole account asks for these and nothing else, so the broker sends one
# queue instead of one per repository
ACCOUNT_EVENTS = ('buildset_started', 'buildset_finished')

# the close codes the scripts look at. 4401 is the private range, 1013 is
# the standard "try again later" for a broker that did not come up
WS_UNAUTHORIZED = 4401
WS_FORBIDDEN = 4403
WS_NOT_FOUND = 4404
WS_NOT_READY = 1013

# the connector binds the queues after asking the master for a stream, so a
# page that starts reading before that loses the first events
READY_TIMEOUT = 15
POLL_INTERVAL = 0.1

# a tab that stops reading must not grow the process memory
QUEUE_SIZE = 1000


class Subscriber:

    """One tab reading the events of one repository."""

    def __init__(self, connector, queue, user, repo_id, events, callback):
        self.connector = connector
        self.queue = queue
        self.user = user
        self.repo_id = repo_id
        self.events = events
        self.callback = callback
        self.closed = False

    @property
    def connected(self):
        """Tells if the broker queues of this subscription are bound."""

        return bool(getattr(self.connector, '_connected', False))

    async def wait_ready(self, timeout=READY_TIMEOUT):
        """Waits until the events can arrive, and tells if they can."""

        loop = asyncio.get_event_loop()
        deadline = loop.time() + timeout

        while not self.closed:
            if self.connected:
                return True
            if loop.time() >= deadline:
                return False
            await asyncio.sleep(POLL_INTERVAL)

        return False

    async def get(self):
        """Returns the next event, or ``None`` when the subscription ended."""

        return await self.queue.get()

    def close(self):
        """Ends the subscription. Safe to call more than once."""

        if self.closed:
            return

        self.closed = True
        self._wake()
        self._release()

    def _wake(self):
        # the reader is blocked on get(), and close() is sync, so the way out
        # is a sentinel in the queue
        try:
            self.queue.put_nowait(None)
        except asyncio.QueueFull:
            # the tab is not reading, so there is nobody to wake
            pass

    def _release(self):
        from toxicwebui.connectors import StreamConnector

        try:
            StreamConnector.unplug(self.user, self.repo_id, self.events,
                                   self.callback)
        except KeyError:
            # another tab of the same user released the instance first
            pass


async def subscribe(user, repo_id, events=EVENTS):
    """Plugs one tab into the events of a repository.

    ``StreamConnector`` is imported here because it reads the settings while
    it is imported, and the settings module only exists after the app loaded
    the settings file.
    """

    from toxicwebui.connectors import StreamConnector

    events = list(events)
    wanted = frozenset(events)
    queue = asyncio.Queue(QUEUE_SIZE)

    def callback(sender, **message):
        # message_arrived is one signal for the whole process, and a connector
        # published what it consumed: the tab that only asked for the events
        # of the waterfall was receiving the step output of the page of a
        # build open in another browser. The list of this subscription is the
        # only filter that holds
        if message.get('event_type') not in wanted:
            return

        # sync on purpose: asyncblink wraps coroutine receivers in tasks, and
        # a task per event loses their order
        try:
            queue.put_nowait(message)
        except asyncio.QueueFull:
            pass

    connector = await StreamConnector.plug(user, repo_id, events, callback)
    return Subscriber(connector, queue, user, repo_id, events, callback)


async def serve_repository(websocket, user, full_name, events=EVENTS):
    """Forwards the events of the repository ``full_name`` to one tab.

    The route owns the socket, so the session and the permissions are
    checked here and the tab gets the close code the script knows.
    """

    if user is None:
        await websocket.close(code=WS_UNAUTHORIZED)
        return

    try:
        repo = await RepositoryInterface.get(user, repo_name_or_id=full_name)
    except RepositoryDoesNotExist:
        await websocket.close(code=WS_NOT_FOUND)
        return
    except NotEnoughPerms:
        await websocket.close(code=WS_FORBIDDEN)
        return

    await websocket.accept()
    subscriber = await subscribe(user, str(repo.id), events)
    await forward(websocket, subscriber)


async def _wait_disconnect(websocket, subscriber):
    """Ends the subscription when the tab goes away.

    Nothing is read from the socket, so without this the loop would sit on
    the queue of a tab that is gone and the connector would hold the broker
    channel until the queue expires.
    """

    try:
        while True:
            message = await websocket.receive()
            if message.get('type') == 'websocket.disconnect':
                return
    except (WebSocketDisconnect, RuntimeError):
        return
    finally:
        subscriber.close()


async def forward(websocket, subscriber):
    """Sends the events of ``subscriber`` until the tab or the stream ends.

    The first frame is ``{"event_type": "ready"}``: until then the events
    can be lost, so the script waits for it before trusting the page.
    """

    reader = asyncio.ensure_future(_wait_disconnect(websocket, subscriber))

    try:
        mark = timing_start()
        ready = await subscriber.wait_ready()
        timing(mark, 'stream: wait_ready')
        if not ready:
            await websocket.close(code=WS_NOT_READY)
            return

        await websocket.send_json({'event_type': 'ready'})
        while True:
            message = await subscriber.get()
            if message is None:
                break
            await websocket.send_json(message)

        # the route owns the socket, and starlette does not close it when the
        # endpoint returns, so the last frame has to be said here
        await websocket.close()
    except (WebSocketDisconnect, RuntimeError):
        # the tab closed between two events. Nothing to report.
        pass
    finally:
        reader.cancel()
        subscriber.close()
