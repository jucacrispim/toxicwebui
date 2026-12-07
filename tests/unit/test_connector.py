# -*- coding: utf-8 -*-

# Copyright 2017, 2023 Juca Crispim <juca@poraodojuca.net>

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
from unittest import TestCase
from unittest.mock import MagicMock, Mock, patch, AsyncMock

from asyncamqp.exceptions import ConsumerTimeout

from toxicwebui import connectors
from tests import async_test


class FakeConsumer:

    """A consumer that answers with a fixed list of bodies and stops the
    connector when the list is over."""

    def __init__(self, owner, bodies):
        self.owner = owner
        self.bodies = list(bodies)
        self.closed = False

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        self.closed = True

    async def fetch_message(self, cancel_on_timeout=True):
        if not self.bodies:
            self.owner._connected = False
            raise ConsumerTimeout('no more messages')

        msg = MagicMock()
        msg.body = self.bodies.pop(0)
        msg.acknowledge = AsyncMock()
        return msg


class StreamConnectorTest(TestCase):

    def tearDown(self):
        connectors.StreamConnector._instances = {}
        connectors._BrokerConnection.instance = None

    @patch.object(connectors.StreamConnector, '_listen', MagicMock())
    @async_test
    async def test_prepare_instance_new(self):

        listen = MagicMock()
        user = MagicMock()

        async def _listen(self):
            listen()

        connectors.StreamConnector._listen = _listen
        inst = await connectors.StreamConnector._prepare_instance(
            user, 'repo-id', [])
        await asyncio.sleep(0)
        self.assertEqual(inst.clients_connected, 1)
        self.assertTrue(listen.called)

    @patch.object(connectors.StreamConnector, '_listen', MagicMock())
    @async_test
    async def test_prepare_instance_new_no_id(self):

        listen = MagicMock()
        user = MagicMock()
        user.id = 'some-id'

        async def _listen(self):
            listen()

        connectors.StreamConnector._listen = _listen
        inst = await connectors.StreamConnector._prepare_instance(user,
                                                                  None,
                                                                  [])
        await asyncio.sleep(0)
        self.assertEqual(inst.clients_connected, 1)
        self.assertTrue(listen.called)
        key = ('some-id', connectors.StreamConnector.NONE_REPO_ID,
               ','.join([]))
        self.assertIn(key, connectors.StreamConnector._instances)

    @async_test
    async def test_prepare_instance(self):
        repo_id = 'some-repo-id'
        user = MagicMock()
        user.id = 'some-id'
        connector = connectors.StreamConnector(user, repo_id, [])
        connector.clients_connected += 1
        connectors.StreamConnector._instances = {
            (user.id, repo_id, ''): connector}
        inst = await connectors.StreamConnector._prepare_instance(user,
                                                                  repo_id,
                                                                  [])
        self.assertIs(inst, connector)
        self.assertEqual(connector.clients_connected, 2)

    def test_release_instance_disconnect(self):
        inst = MagicMock()
        user = MagicMock()
        user.id = 'some-id'
        inst.clients_connected = 1
        event_types = ['build_started', 'build_finished']
        connectors.StreamConnector._instances = {
            ('some-id', 'some-repo', ','.join(event_types)): inst}
        connectors.StreamConnector._release_instance(user, 'some-repo',
                                                     event_types)
        self.assertTrue(inst._disconnect.called)
        self.assertFalse(connectors.StreamConnector._instances)

    def test_release_instance_disconnect_no_id(self):
        inst = MagicMock()
        inst.clients_connected = 1
        user = MagicMock()
        user.id = 'some-id'
        event_types = ['build_started', 'build_finished']
        key = (user.id, connectors.StreamConnector.NONE_REPO_ID, ','.join(
            event_types))
        connectors.StreamConnector._instances = {key: inst}
        connectors.StreamConnector._release_instance(user, None, event_types)
        self.assertTrue(inst._disconnect.called)
        self.assertFalse(connectors.StreamConnector._instances)

    def test_release_instance(self):
        inst = MagicMock()
        inst.clients_connected = 2
        user = MagicMock()
        user.id = 'some-id'
        connectors.StreamConnector._instances = {
            (user.id, 'some-repo', 'build_started,build_finished'): inst}
        event_types = ['build_started', 'build_finished']
        connectors.StreamConnector._release_instance(user, 'some-repo',
                                                     event_types)
        self.assertFalse(inst.disconnect.called)
        self.assertEqual(connectors.StreamConnector._instances[
            (user.id, 'some-repo', 'build_started,build_finished')
        ].clients_connected, 1)

    @patch.object(connectors, 'get_connection', AsyncMock())
    @patch.object(connectors, 'get_hole_client', AsyncMock())
    @async_test
    async def test_connect(self):
        user = MagicMock()
        user.id = 'some-id'
        stream = {'exchange': 'toxicbuild.events', 'queue': 'ui-events-1',
                  'output_exchange': 'toxicbuild.step-output',
                  'output_queue': 'ui-output-1'}
        client = MagicMock(connect2stream=AsyncMock(return_value=stream))
        connectors.get_hole_client.return_value = client
        exchange = MagicMock(consume_queue=AsyncMock(side_effect=[
            'events-consumer', 'output-consumer']))
        connectors.get_hole_client.reset_mock()

        with patch.object(connectors.tcexchange, 'Exchange',
                          MagicMock(return_value=exchange)):
            c = connectors.StreamConnector(user, 'some-repo', [])
            await c._connect()

        self.assertTrue(client.connect2stream.called)
        self.assertTrue(client.disconnect.called)
        self.assertEqual(c.consumers, ['events-consumer',
                                       'output-consumer'])
        self.assertTrue(c._connected)

    @patch.object(connectors, 'get_connection', AsyncMock())
    @patch.object(connectors, 'get_hole_client', AsyncMock())
    @async_test
    async def test_connect_without_output(self):
        user = MagicMock()
        user.id = 'some-id'
        stream = {'exchange': 'toxicbuild.events', 'queue': 'ui-events-1',
                  'output_exchange': 'toxicbuild.step-output',
                  'output_queue': None}
        client = MagicMock(connect2stream=AsyncMock(return_value=stream))
        connectors.get_hole_client.return_value = client
        exchange = MagicMock(consume_queue=AsyncMock(
            return_value='events-consumer'))

        with patch.object(connectors.tcexchange, 'Exchange',
                          MagicMock(return_value=exchange)):
            c = connectors.StreamConnector(user, 'some-repo', [])
            await c._connect()

        self.assertEqual(c.consumers, ['events-consumer'])
        self.assertEqual(exchange.consume_queue.call_count, 1)

    @async_test
    async def test_connect_connected(self):
        user = MagicMock()
        user.id = 'some-id'

        c = connectors.StreamConnector(user, 'http://bla.com/repo.git', [])
        c.log = MagicMock()
        c._connected = True
        await c._connect()
        self.assertTrue(c.log.called)

    @async_test
    async def test_get_connection_connects_once(self):
        conn = MagicMock(connect=AsyncMock())
        fake_settings = MagicMock(RABBITMQ_CONNECTION={'host': 'localhost'})
        with patch.object(connectors.tcexchange, 'AmqpConnection',
                          MagicMock(return_value=conn)) as amqp, \
             patch('toxicwebui.settings', fake_settings):
            first = await connectors.get_connection()
            second = await connectors.get_connection()

        self.assertEqual(first, conn)
        self.assertEqual(second, conn)
        self.assertEqual(amqp.call_count, 1)
        self.assertEqual(conn.connect.call_count, 1)

    def test_disconnect(self):
        user = MagicMock()
        user.id = 'some-id'

        c = connectors.StreamConnector(user, 'https://ble.net/repo.git', [])
        c.consumers = [Mock()]
        c._connected = True
        c._disconnect()
        self.assertFalse(c._connected)
        self.assertFalse(c._running)
        self.assertFalse(c.consumers)

    def test_get_repo_id_with_build(self):
        user = MagicMock()
        user.id = 'some-id'

        c = connectors.StreamConnector(user, 'https://ble.net/repo.git', [])
        body = {'build': {'repository': {'id': 'repo-build-id'}}}
        repo_id = c._get_repo_id(body)
        self.assertEqual(repo_id, 'repo-build-id')

    def test_get_repo_id_with_repo(self):
        user = MagicMock()
        user.id = 'some-id'

        c = connectors.StreamConnector(user, 'https://ble.net/repo.git', [])
        body = {'repository': {'id': 'repo-build-id'}}
        repo_id = c._get_repo_id(body)
        self.assertEqual(repo_id, 'repo-build-id')

    @patch.object(connectors, 'message_arrived', MagicMock())
    @async_test
    async def test_consume(self):
        user = MagicMock()
        user.id = 'some-id'

        inst = connectors.StreamConnector(user, 'some-repo',
                                          ['build_started'])
        inst._connected = True
        body = {'repository': {'id': 'some-repo'},
                'event_type': 'build_started'}
        consumer = FakeConsumer(inst, [body])

        await inst._consume(consumer)
        self.assertTrue(connectors.message_arrived.send.called)
        self.assertTrue(consumer.closed)

    @patch.object(connectors, 'message_arrived', MagicMock())
    @async_test
    async def test_listen(self):
        user = MagicMock()
        user.id = 'some-id'

        inst = connectors.StreamConnector(user, 'some-repo', [])
        inst._connect = AsyncMock()
        inst._connected = True
        inst.consumers = [FakeConsumer(inst, [])]

        await inst._listen()
        self.assertFalse(connectors.message_arrived.send.called)

    @patch.object(connectors, 'message_arrived', MagicMock())
    @async_test
    async def test_listen_retries_when_connect_fails(self):
        user = MagicMock()
        user.id = 'some-id'

        inst = connectors.StreamConnector(user, 'some-repo', [])
        inst.RECONNECT_INTERVAL = 0
        inst.log = MagicMock()
        inst._connect = AsyncMock(
            side_effect=[Exception('no broker'), None])
        inst.consumers = [FakeConsumer(inst, [])]

        await inst._listen()
        self.assertEqual(inst._connect.call_count, 2)
        self.assertTrue(inst.log.called)

    @patch.object(connectors, 'message_arrived', MagicMock())
    @async_test
    async def test_listen_retries_when_a_stream_breaks(self):
        user = MagicMock()
        user.id = 'some-id'

        inst = connectors.StreamConnector(user, 'some-repo', [])
        inst.RECONNECT_INTERVAL = 0
        inst.log = MagicMock()
        inst._connect = AsyncMock()
        inst.consumers = [Mock(), Mock()]

        async def broken(consumer):
            raise Exception('connection closed')

        inst._consume = broken

        await inst._listen()
        self.assertTrue(inst.log.called)
        self.assertEqual(inst._connect.call_count, 2)

    @patch.object(connectors, 'message_arrived', MagicMock())
    @async_test
    async def test_listen_stops_when_unplugged_during_reconnect(self):
        user = MagicMock()
        user.id = 'some-id'

        inst = connectors.StreamConnector(user, 'some-repo', [])
        inst.RECONNECT_INTERVAL = 0
        inst.log = MagicMock()

        async def connect():
            inst._disconnect()
            raise Exception('gone')

        inst._connect = connect

        await inst._listen()
        self.assertFalse(inst._running)

    @async_test
    async def test_wait_reconnect_not_running(self):
        user = MagicMock()
        user.id = 'some-id'

        inst = connectors.StreamConnector(user, 'some-repo', [])
        inst.RECONNECT_INTERVAL = 0
        inst.log = MagicMock()
        inst._running = False

        await inst._wait_reconnect()
        self.assertFalse(inst.log.called)

    @patch.object(connectors, 'message_arrived', MagicMock())
    @async_test
    async def test_handle_body(self):
        user = MagicMock()
        user.id = 'some-id'

        inst = connectors.StreamConnector(user, 'some-repo',
                                          ['build_started'])
        inst._handle_body({'repository': {'id': 'some-repo'},
                           'event_type': 'build_started'})
        self.assertTrue(connectors.message_arrived.send.called)

    @patch.object(connectors, 'message_arrived', MagicMock())
    @async_test
    async def test_handle_body_repo_added_goes_to_account_stream(self):
        user = MagicMock()
        user.id = 'some-id'

        inst = connectors.StreamConnector(
            user, connectors.StreamConnector.NONE_REPO_ID, ['repo_added'])
        inst._handle_body({'id': 'some-repo', 'name': 'some-repo',
                           'event_type': 'repo_added'})
        self.assertTrue(connectors.message_arrived.send.called)

    @patch.object(connectors, 'message_arrived', MagicMock())
    @async_test
    async def test_handle_body_event_not_requested(self):
        user = MagicMock()
        user.id = 'some-id'

        inst = connectors.StreamConnector(user, 'some-repo',
                                          ['build_finished'])
        inst._handle_body({'repository': {'id': 'some-repo'},
                           'event_type': 'build_started'})
        self.assertFalse(connectors.message_arrived.send.called)

    @patch.object(connectors, 'message_arrived', MagicMock())
    @async_test
    async def test_handle_body_wrong_repo(self):
        user = MagicMock()
        user.id = 'some-id'

        inst = connectors.StreamConnector(user, 'other-repo',
                                          ['build_started'])
        inst._handle_body({'repository': {'id': 'some-repo'},
                           'event_type': 'build_started'})
        self.assertFalse(connectors.message_arrived.send.called)

    @patch.object(connectors, 'message_arrived', MagicMock())
    @async_test
    async def test_handle_body_repo_status_changed(self):
        user = MagicMock()
        user.id = 'some-id'

        inst = connectors.StreamConnector(
            user, connectors.StreamConnector.NONE_REPO_ID,
            ['repo_status_changed'])
        inst._handle_body({'repository': {'id': 'some-repo'},
                           'event_type': 'repo_status_changed'})
        self.assertTrue(connectors.message_arrived.send.called)

    @patch.object(connectors, 'message_arrived', MagicMock())
    @patch.object(connectors.StreamConnector, '_prepare_instance',
                  AsyncMock())
    @async_test
    async def test_plug(self):
        user = MagicMock()
        user.id = 'some-id'

        repo_id = 'asfd'

        def callback(msg):
            return None

        await connectors.StreamConnector.plug(user, repo_id,
                                              ['some-event', 'other'],
                                              callback)
        self.assertTrue(connectors.message_arrived.connect.called)
        self.assertTrue(connectors.StreamConnector._prepare_instance.called)

    @patch.object(connectors, 'message_arrived', MagicMock())
    @patch.object(connectors.StreamConnector, '_prepare_instance',
                  AsyncMock())
    @async_test
    async def test_plug_without_repo_id(self):
        user = MagicMock()
        user.id = 'some-id'

        repo_id = None

        def callback(msg):
            return None

        await connectors.StreamConnector.plug(user, repo_id, ['event'],
                                              callback)
        called_kw = connectors.message_arrived.connect.call_args[1]
        self.assertFalse(called_kw)
        self.assertTrue(connectors.message_arrived.connect.called)

    @patch.object(connectors, 'message_arrived', MagicMock())
    @patch.object(connectors.StreamConnector, '_release_instance', MagicMock())
    def test_unplug(self):
        user = MagicMock()
        user.id = 'some-id'

        repo_id = 'asdf'

        def callback(msg):
            return None

        event_types = ['build_started', 'build_finished']
        connectors.StreamConnector.unplug(user, repo_id, event_types, callback)
        self.assertTrue(connectors.message_arrived.disconnect.called)
        self.assertTrue(connectors.StreamConnector._release_instance.called)

    @patch.object(connectors, 'message_arrived', MagicMock())
    @patch.object(connectors.StreamConnector, '_release_instance', MagicMock())
    def test_unplug_without_repo_id(self):
        user = MagicMock()
        user.id = 'some-id'

        def callback(msg):
            return None

        connectors.StreamConnector.unplug(user, None, ['event'], callback)

        # plug() registers an account callback with no sender, and a
        # disconnect that passes sender=None matches nothing
        called_kw = connectors.message_arrived.disconnect.call_args[1]
        self.assertFalse(called_kw)

    @patch.object(connectors.StreamConnector, '_prepare_instance',
                  AsyncMock())
    @patch.object(connectors.StreamConnector, '_release_instance',
                  MagicMock())
    @async_test
    async def test_unplug_of_an_account_callback(self):
        user = MagicMock()
        user.id = 'some-id'
        received = []

        def callback(sender, **message):
            received.append(message['event_type'])

        await connectors.StreamConnector.plug(user, None, ['build_started'],
                                              callback)
        connectors.message_arrived.send('repo1', event_type='build_started')
        connectors.StreamConnector.unplug(user, None, ['build_started'],
                                          callback)
        connectors.message_arrived.send('repo1', event_type='build_started')

        self.assertEqual(['build_started'], received)
