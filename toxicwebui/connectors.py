# -*- coding: utf-8 -*-

# Copyright 2017 Juca Crispim <juca@poraodojuca.net>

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
import traceback
from asyncio import ensure_future, gather

from asyncamqp.exceptions import ConsumerTimeout
from asyncblink import signal
from toxiccommon import exchange as tcexchange
from toxiccommon.client import get_hole_client
from toxiccore.utils import LoggerMixin
from toxicwebui.utils import get_client_settings, timing, timing_start


message_arrived = signal('message-arrived')

# events that are sent to the stream of the whole account, not of a repo.
# Their body carries the repository dict at the top level, so there is no
# repository id to route them by.
NO_REPO_EVENTS = ['repo_status_changed', 'repo_added', 'buildset_started',
                  'buildset_finished', 'buildset_added']


class _BrokerConnection:
    """Holds the broker connection of this process."""

    instance = None


async def get_connection():
    """Returns the connection to the broker. Connects once for the whole
    process."""

    if _BrokerConnection.instance is None:
        from toxicwebui import settings
        conn = tcexchange.AmqpConnection(**settings.RABBITMQ_CONNECTION)
        await conn.connect()
        _BrokerConnection.instance = conn
    return _BrokerConnection.instance


class StreamConnector(LoggerMixin):
    """Class responsible for connecting the ui with the master's stream.
    It is done so we don't have one connection open for each client.

    The master answers a stream request with the names of the queues to
    consume. We consume them here and distribute the messages in this
    process through ``message_arrived``. To use it, plug a callback:

    .. code-block:: python

       from toxicwebui.models import Repository
       repo = await Repository.get(id='some-id')

       def callback(sender, **message):
           print(message)

       StreamConnector.plug(user, repo.id, events, callback)

    When you are done, unplug it.

    .. code-block:: python

       StreamConnector.unplug(user, repo.id, events, callback)

    """

    NONE_REPO_ID = 'NONE-REPO-ID'
    # seconds to wait before asking the master for a new stream
    RECONNECT_INTERVAL = 5
    # limit is not implemented
    _clients_limit = 10
    _instances = {}

    def __init__(self, user, repo_id, events):
        self.clients_connected = 0
        self.consumers = []
        self.repo_id = repo_id
        self.user = user
        self.events = events
        self._tasks = []
        self._connected = False
        self._running = False

    async def _connect(self):
        if self._connected:
            self.log('Client already connected', level='warning')
            return

        client_settings = get_client_settings()

        mark = timing_start()
        client = await get_hole_client(self.user, **client_settings)
        timing(mark, 'stream: hole connect')

        mark = timing_start()
        stream = await client.connect2stream({'event_types': self.events})
        client.disconnect()
        timing(mark, 'stream: connect2stream')

        mark = timing_start()
        conn = await get_connection()
        pairs = ((stream['exchange'], stream['queue']),
                 (stream.get('output_exchange'), stream.get('output_queue')))
        for exchange_name, queue_name in pairs:
            if not queue_name:
                continue
            exc = tcexchange.Exchange(exchange_name, connection=conn,
                                      exchange_type='topic')
            consumer = await exc.consume_queue(queue_name, timeout=100)
            self.consumers.append(consumer)

        timing(mark, 'stream: queues')
        self._connected = True

    def _disconnect(self):
        self._running = False
        self._connected = False
        self._cancel_tasks()
        self.consumers = []

    def _reset(self):
        self._connected = False
        self._cancel_tasks()
        self.consumers = []

    def _cancel_tasks(self):
        # a consumer blocked in fetch_message only leaves the loop when a
        # message arrives, so without this it stays alive after the browser
        # is gone, holding a channel
        for task in self._tasks:
            task.cancel()
        self._tasks = []

    def _get_repo_id(self, body):
        if 'build' in body.keys():
            return body.get('build').get('repository').get('id')
        return body.get('repository', {}).get('id') or self.NONE_REPO_ID

    async def _listen(self):

        self._running = True
        while self._running:
            try:
                await self._connect()
            except Exception:
                self.log(traceback.format_exc(), level='error')
                self._reset()
                await self._wait_reconnect()
                continue

            self._tasks = [ensure_future(self._consume(consumer))
                           for consumer in self.consumers]
            try:
                await gather(*self._tasks)
            except Exception:
                # one stream broke. The others would keep reading a
                # connection we are about to drop
                self.log(traceback.format_exc(), level='error')
                self._reset()
                await self._wait_reconnect()
            else:
                return

    async def _wait_reconnect(self):
        # a closed browser unplugged us, so there is nobody to reconnect for
        if not self._running:
            return

        msg = 'Ui stream lost. Reconnecting in {}s'.format(
            self.RECONNECT_INTERVAL)
        self.log(msg, level='warning')
        await asyncio.sleep(self.RECONNECT_INTERVAL)

    async def _consume(self, consumer):
        async with consumer:
            while self._connected:
                try:
                    msg = await consumer.fetch_message(
                        cancel_on_timeout=False)
                except ConsumerTimeout:
                    continue
                await msg.acknowledge()
                self._handle_body(msg.body)

    def _handle_body(self, body):
        event = body.get('event_type')
        # the names here are the ones the master publishes, not the names of
        # its signals: the step output arrives as step_output_info
        if event not in self.events:
            return

        repo_id = self._get_repo_id(body)
        self.log('message {} arrived for {}'.format(event, repo_id),
                 level='debug')
        if repo_id == self.repo_id or (event in NO_REPO_EVENTS and
                                       self.repo_id == self.NONE_REPO_ID):
            message_arrived.send(repo_id, **body)

    @classmethod
    async def _prepare_instance(cls, user, repo_id, events):
        """Returns an instance of
        :class:`toxicwebui.connectors.StreamConnector` that will
        notify about messages from a specific repository.

        :param repo_id: Id of a repository. If repo_id is None, a default
          :attr:`toxicwebui.connectors.StreamConnector` will be used as
          the key.
        :param events: The events that will be received."""

        if repo_id is None:
            repo_id = cls.NONE_REPO_ID

        key = (user.id, repo_id, ','.join(events))
        inst = cls._instances.get(key)
        if not inst:
            inst = cls(user, repo_id, events)
            inst.log('New connection instance', level='debug')
            cls._instances[key] = inst
            ensure_future(inst._listen())

        inst.clients_connected += 1
        return inst

    @classmethod
    def _release_instance(cls, user, repo_id, events):
        if repo_id is None:
            repo_id = cls.NONE_REPO_ID

        joined_events = ','.join(events)
        instance_key = (user.id, repo_id, joined_events)
        conn = cls._instances[instance_key]
        conn.clients_connected -= 1
        conn.log('Releasing instance. Connected clients {}'.format(
            conn.clients_connected), level='debug')

        if conn.clients_connected < 1:
            conn._disconnect()
            cls._instances.pop(instance_key)

    @classmethod
    async def plug(cls, user, repo_id, events, callback):
        """Connects ``callback`` to events sent by a repository.

        :param user: The requester user.
        :param repo_id: The Id of a repository. Messages sent by this
          repository will trigger ``callback``. If repo_id is None, messages
          from all repositories will be sent to ``callback``.
        :param events: The events that will return messages.
        :param callback: A callable that will handle messages from
          a repository.

        Returns the instance that will receive the messages. Its
        ``_connected`` attribute tells if the queues are already bound,
        which is what a caller needs to know before it acts on a repository.
        """

        inst = await cls._prepare_instance(user, repo_id, events)
        kw = {}
        if repo_id is not None:
            kw = {'sender': repo_id}

        message_arrived.connect(callback, **kw)
        return inst

    @classmethod
    def unplug(cls, user, repo_id, events, callback):
        """Disconnects ``callback`` from events sent by a repository.

        :param user: The requester user.
        :param repo_id: The id of a repository.
        :param events: A list of events that will return messages.
        :param callback: A callable that will handle messages from
          a repository."""

        kw = {}
        if repo_id is not None:
            kw = {'sender': repo_id}

        # without the sender kwarg blinker disconnects from ANY, which is how
        # plug() registered a callback for the whole account
        message_arrived.disconnect(callback, **kw)
        cls._release_instance(user, repo_id, events)
