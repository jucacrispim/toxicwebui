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

import asyncio
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import AsyncMock, MagicMock, patch

from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from tests import async_test
from tests.unit.ui.base import login_cookies, make_user
from toxiccommon.exceptions import NotEnoughPerms, RepositoryDoesNotExist
from toxiccommon.interfaces import RepositoryInterface
from toxicwebui.ui import stream
from toxicwebui.ui.app import create_app
from toxicwebui.ui.views import repos, waterfall

URL = '/juca/tupi/stream'


class FlakyConnector:
    """Not connected on the first look, connected on the second."""

    def __init__(self):
        self.looks = 0

    @property
    def _connected(self):
        self.looks += 1
        return self.looks > 1


class FakeConnector:

    def __init__(self, connected=True):
        self._connected = connected


class FakeSubscriber:

    def __init__(self, messages=None, ready=True):
        self.messages = list(messages or [])
        self.is_ready = ready
        self.closed = False

    async def wait_ready(self, timeout=None):
        return self.is_ready

    async def get(self):
        if not self.messages:
            return None
        return self.messages.pop(0)

    def close(self):
        self.closed = True


class FakeWebSocket:

    def __init__(self, cookies=None, messages=None, receive_error=None,
                 send_error=None):
        self.cookies = cookies or {}
        self.accepted = False
        self.closed_code = None
        self.sent = []
        self._messages = list(messages or [])
        self._receive_error = receive_error
        self._send_error = send_error

    async def accept(self):
        self.accepted = True

    async def close(self, code=1000):
        self.closed_code = code

    async def send_json(self, body):
        if self._send_error:
            raise self._send_error
        self.sent.append(body)

    async def receive(self):
        if self._receive_error:
            raise self._receive_error
        if self._messages:
            return self._messages.pop(0)
        await asyncio.sleep(3600)


class SubscribeTest(TestCase):

    def setUp(self):
        super().setUp()
        self.plug = AsyncMock(return_value=FakeConnector())

    @async_test
    async def test_plug_receives_the_events(self):
        with patch('toxicwebui.connectors.StreamConnector.plug', self.plug):
            subscriber = await stream.subscribe(make_user(), 'repo1')

        args = self.plug.call_args[0]
        self.assertEqual('repo1', args[1])
        self.assertEqual(list(stream.EVENTS), args[2])
        self.assertIsInstance(subscriber, stream.Subscriber)

    @async_test
    async def test_messages_land_in_the_queue(self):
        with patch('toxicwebui.connectors.StreamConnector.plug', self.plug):
            subscriber = await stream.subscribe(make_user(), 'repo1')

        subscriber.callback('repo1', event_type='build_started')

        message = await subscriber.get()
        self.assertEqual({'event_type': 'build_started'}, message)

    @async_test
    async def test_a_full_queue_drops_the_message(self):
        with patch('toxicwebui.connectors.StreamConnector.plug', self.plug), \
                patch.object(stream, 'QUEUE_SIZE', 1):
            subscriber = await stream.subscribe(make_user(), 'repo1')

        subscriber.callback('repo1', event_type='build_started')
        subscriber.callback('repo1', event_type='build_finished')

        message = await subscriber.get()
        self.assertEqual({'event_type': 'build_started'}, message)

    @async_test
    async def test_an_event_the_tab_did_not_ask_for_is_dropped(self):
        # message_arrived is one signal for the whole process. A tab that
        # watches the waterfall was receiving the output of the step of a
        # page of a build open in another browser, and paintStep read the
        # chunk as a status
        with patch('toxicwebui.connectors.StreamConnector.plug', self.plug):
            subscriber = await stream.subscribe(make_user(), 'repo1')

        subscriber.callback('repo1', event_type='step_output_info',
                            output='a line')
        subscriber.callback('repo1', event_type='build_started')

        message = await subscriber.get()
        self.assertEqual({'event_type': 'build_started'}, message)
        self.assertTrue(subscriber.queue.empty())

    @async_test
    async def test_the_page_of_a_build_gets_the_output(self):
        # it asks for BUILD_EVENTS, so the chunk is its
        with patch('toxicwebui.connectors.StreamConnector.plug', self.plug):
            subscriber = await stream.subscribe(make_user(), 'repo1',
                                                stream.BUILD_EVENTS)

        subscriber.callback('repo1', event_type='step_output_info',
                            output='a line')

        message = await subscriber.get()
        self.assertEqual('step_output_info', message['event_type'])

    @async_test
    async def test_queued_message_is_delivered(self):
        with patch('toxicwebui.connectors.StreamConnector.plug', self.plug):
            subscriber = await stream.subscribe(make_user(), 'repo1')

        subscriber.queue.put_nowait({'event_type': 'queued'})

        self.assertEqual({'event_type': 'queued'}, await subscriber.get())

    @async_test
    async def test_plug_of_the_whole_account(self):
        with patch('toxicwebui.connectors.StreamConnector.plug', self.plug):
            await stream.subscribe(make_user(), None, stream.ACCOUNT_EVENTS)

        args = self.plug.call_args[0]
        self.assertIsNone(args[1])
        self.assertEqual(list(stream.ACCOUNT_EVENTS), args[2])


class SubscriberTest(TestCase):

    def _subscriber(self, connected=True):
        queue = asyncio.Queue(stream.QUEUE_SIZE)
        return stream.Subscriber(FakeConnector(connected), queue, make_user(),
                                 'repo1', list(stream.EVENTS), lambda *a: None)

    @async_test
    async def test_connected(self):
        self.assertTrue(self._subscriber().connected)
        self.assertFalse(self._subscriber(connected=False).connected)

    @async_test
    async def test_connected_without_the_attribute(self):
        queue = asyncio.Queue()
        subscriber = stream.Subscriber(object(), queue, make_user(), 'repo1',
                                       [], lambda *a: None)

        self.assertFalse(subscriber.connected)

    @async_test
    async def test_wait_ready(self):
        self.assertTrue(await self._subscriber().wait_ready(timeout=0))

    @async_test
    async def test_wait_ready_times_out(self):
        subscriber = self._subscriber(connected=False)

        self.assertFalse(await subscriber.wait_ready(timeout=0))

    @async_test
    async def test_wait_ready_polls_until_connected(self):
        queue = asyncio.Queue()
        subscriber = stream.Subscriber(FlakyConnector(), queue, make_user(),
                                       'repo1', [], lambda *a: None)

        with patch.object(stream, 'POLL_INTERVAL', 0):
            returned = await subscriber.wait_ready(timeout=5)

        self.assertTrue(returned)

    @async_test
    async def test_wait_ready_after_close(self):
        subscriber = self._subscriber(connected=False)
        subscriber.closed = True

        self.assertFalse(await subscriber.wait_ready())

    @async_test
    async def test_wake(self):
        subscriber = self._subscriber()

        subscriber._wake()

        self.assertIsNone(await subscriber.get())

    @async_test
    async def test_wake_with_a_full_queue(self):
        queue = asyncio.Queue(1)
        queue.put_nowait('event')
        subscriber = stream.Subscriber(FakeConnector(), queue, make_user(),
                                       'repo1', [], lambda *a: None)

        subscriber._wake()

        self.assertEqual('event', await subscriber.get())

    @async_test
    async def test_close(self):
        subscriber = self._subscriber()
        unplug = MagicMock()

        with patch('toxicwebui.connectors.StreamConnector.unplug', unplug):
            subscriber.close()

        self.assertTrue(subscriber.closed)
        unplug.assert_called_once()

    @async_test
    async def test_close_twice(self):
        subscriber = self._subscriber()
        unplug = MagicMock()

        with patch('toxicwebui.connectors.StreamConnector.unplug', unplug):
            subscriber.close()
            subscriber.close()

        self.assertEqual(1, unplug.call_count)

    @async_test
    async def test_release_of_a_gone_instance(self):
        subscriber = self._subscriber()
        unplug = MagicMock(side_effect=KeyError)

        with patch('toxicwebui.connectors.StreamConnector.unplug', unplug):
            subscriber.close()

        self.assertTrue(subscriber.closed)


class EndpointTest(TestCase):

    def _call(self, websocket, subscriber=None, repo=None, error=None):
        getter = AsyncMock(return_value=repo or SimpleNamespace(id='repo1'),
                           side_effect=error)
        subscriber = subscriber or FakeSubscriber()

        async def run():
            with patch.object(RepositoryInterface, 'get', getter), \
                    patch.object(stream, 'subscribe',
                                 AsyncMock(return_value=subscriber)):
                await waterfall.stream_events(websocket, 'juca', 'tupi')

        return run, subscriber

    @async_test
    async def test_without_a_session(self):
        websocket = FakeWebSocket()
        run, _ = self._call(websocket)

        await run()

        self.assertEqual(stream.WS_UNAUTHORIZED, websocket.closed_code)
        self.assertFalse(websocket.accepted)

    @async_test
    async def test_repository_does_not_exist(self):
        websocket = FakeWebSocket(cookies=login_cookies())
        run, _ = self._call(websocket, error=RepositoryDoesNotExist())

        await run()

        self.assertEqual(stream.WS_NOT_FOUND, websocket.closed_code)

    @async_test
    async def test_not_enough_perms(self):
        websocket = FakeWebSocket(cookies=login_cookies())
        run, _ = self._call(websocket, error=NotEnoughPerms())

        await run()

        self.assertEqual(stream.WS_FORBIDDEN, websocket.closed_code)

    @async_test
    async def test_not_ready(self):
        websocket = FakeWebSocket(cookies=login_cookies())
        run, _ = self._call(websocket, subscriber=FakeSubscriber(ready=False))

        await run()

        self.assertTrue(websocket.accepted)
        self.assertEqual(stream.WS_NOT_READY, websocket.closed_code)
        self.assertEqual([], websocket.sent)

    @async_test
    async def test_ready_then_the_events(self):
        websocket = FakeWebSocket(cookies=login_cookies())
        subscriber = FakeSubscriber([{'event_type': 'buildset_added'}])
        run, _ = self._call(websocket, subscriber=subscriber)

        await run()

        self.assertEqual([{'event_type': 'ready'},
                          {'event_type': 'buildset_added'}], websocket.sent)
        self.assertTrue(subscriber.closed)

    @async_test
    async def test_a_tab_that_is_already_gone(self):
        websocket = FakeWebSocket(cookies=login_cookies(),
                                  send_error=RuntimeError('closed'))
        subscriber = FakeSubscriber([{'event_type': 'buildset_added'}])
        run, _ = self._call(websocket, subscriber=subscriber)

        await run()

        self.assertTrue(subscriber.closed)


class AccountEndpointTest(TestCase):

    def _call(self, websocket, subscriber=None):
        subscriber = subscriber or FakeSubscriber()
        subscribe = AsyncMock(return_value=subscriber)

        async def run():
            with patch.object(stream, 'subscribe', subscribe):
                await repos.stream_account(websocket)

        return run, subscriber, subscribe

    @async_test
    async def test_without_a_session(self):
        websocket = FakeWebSocket()
        run, _, subscribe = self._call(websocket)

        await run()

        self.assertEqual(stream.WS_UNAUTHORIZED, websocket.closed_code)
        self.assertFalse(websocket.accepted)
        self.assertFalse(subscribe.called)

    @async_test
    async def test_asks_for_the_events_of_the_account(self):
        websocket = FakeWebSocket(cookies=login_cookies())
        run, _, subscribe = self._call(websocket)

        await run()

        args = subscribe.call_args[0]
        self.assertIsNone(args[1])
        self.assertEqual(stream.ACCOUNT_EVENTS, args[2])

    @async_test
    async def test_ready_then_the_events(self):
        websocket = FakeWebSocket(cookies=login_cookies())
        event = {'event_type': 'buildset_started', 'repository': {'id': 'r1'}}
        run, subscriber, _ = self._call(websocket,
                                        FakeSubscriber([event]))

        await run()

        self.assertEqual([{'event_type': 'ready'}, event], websocket.sent)
        self.assertTrue(subscriber.closed)

    @async_test
    async def test_not_ready(self):
        websocket = FakeWebSocket(cookies=login_cookies())
        run, _, _ = self._call(websocket, FakeSubscriber(ready=False))

        await run()

        self.assertEqual(stream.WS_NOT_READY, websocket.closed_code)
        self.assertEqual([], websocket.sent)


class WaitDisconnectTest(TestCase):

    @async_test
    async def test_disconnect_message(self):
        websocket = FakeWebSocket(messages=[{'type': 'websocket.disconnect'}])
        subscriber = FakeSubscriber()

        await stream._wait_disconnect(websocket, subscriber)

        self.assertTrue(subscriber.closed)

    @async_test
    async def test_disconnect_exception(self):
        websocket = FakeWebSocket(receive_error=WebSocketDisconnect())
        subscriber = FakeSubscriber()

        await stream._wait_disconnect(websocket, subscriber)

        self.assertTrue(subscriber.closed)

    @async_test
    async def test_another_message_keeps_waiting(self):
        websocket = FakeWebSocket(messages=[{'type': 'websocket.receive'},
                                            {'type': 'websocket.disconnect'}])
        subscriber = FakeSubscriber()

        await stream._wait_disconnect(websocket, subscriber)

        self.assertTrue(subscriber.closed)


class AppStreamTest(TestCase):

    def setUp(self):
        super().setUp()
        self.client = TestClient(create_app(), cookies=login_cookies())

    def test_over_the_app(self):
        subscriber = FakeSubscriber([{'event_type': 'buildset_added',
                                      'id': 'bs1'}])
        getter = AsyncMock(return_value=SimpleNamespace(id='repo1'))

        with patch.object(RepositoryInterface, 'get', getter), \
                patch.object(stream, 'subscribe',
                             AsyncMock(return_value=subscriber)):
            with self.client.websocket_connect(URL) as websocket:
                self.assertEqual({'event_type': 'ready'},
                                 websocket.receive_json())
                self.assertEqual('buildset_added',
                                 websocket.receive_json()['event_type'])
                with self.assertRaises(WebSocketDisconnect):
                    websocket.receive_json()

        self.assertTrue(subscriber.closed)


class AppAccountStreamTest(TestCase):

    def setUp(self):
        super().setUp()
        self.client = TestClient(create_app(), cookies=login_cookies())

    def test_over_the_app(self):
        subscriber = FakeSubscriber([{'event_type': 'buildset_started',
                                      'repository': {'id': 'repo1'}}])

        with patch.object(stream, 'subscribe',
                          AsyncMock(return_value=subscriber)):
            with self.client.websocket_connect(repos.STREAM_URL) as socket:
                self.assertEqual({'event_type': 'ready'},
                                 socket.receive_json())
                self.assertEqual('buildset_started',
                                 socket.receive_json()['event_type'])
                with self.assertRaises(WebSocketDisconnect):
                    socket.receive_json()

        self.assertTrue(subscriber.closed)
