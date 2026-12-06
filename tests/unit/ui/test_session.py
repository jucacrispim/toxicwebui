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

import base64
import json
from types import SimpleNamespace
from unittest import TestCase

from tornado.web import create_signed_value, decode_signed_value

from toxicwebui.ui import session
from toxicwebui.ui.config import get_cookie_secret

SECRET = 'a-secret'


class User:

    id = '5b7a125d0f0f15440f7256dd'
    email = 'root@toxicbuild.local'
    username = 'root'


class SessionTest(TestCase):

    def setUp(self):
        self.payload = base64.encodebytes(
            json.dumps({'id': User.id, 'email': User.email,
                        'username': User.username}).encode('utf-8'))

    def test_encode_user(self):
        expected = self.payload
        returned = session.encode_user(User())
        self.assertEqual(expected, returned)

    def test_tornado_reads_our_cookie(self):
        value = session.encode(self.payload, SECRET)

        returned = decode_signed_value(SECRET, session.COOKIE_NAME, value)

        self.assertEqual(self.payload, returned)

    def test_we_read_tornados_cookie(self):
        value = create_signed_value(SECRET, session.COOKIE_NAME,
                                    self.payload).decode()

        returned = session.decode(value, SECRET)

        self.assertEqual(self.payload, returned)

    def test_tampered_cookie(self):
        value = session.encode(self.payload, SECRET)
        tampered = value[:-1] + ('0' if value[-1] != '0' else '1')

        returned = session.decode(tampered, SECRET)

        self.assertIsNone(returned)

    def test_wrong_secret(self):
        value = session.encode(self.payload, SECRET)

        returned = session.decode(value, 'another-secret')

        self.assertIsNone(returned)

    def test_expired_cookie(self):
        value = session.encode(self.payload, SECRET)

        returned = session.decode(value, SECRET, max_age_days=0)

        self.assertIsNone(returned)

    def test_empty_cookie(self):
        self.assertIsNone(session.decode(None, SECRET))
        self.assertIsNone(session.decode('', SECRET))

    def test_wrong_version(self):
        value = session.encode(self.payload, SECRET)
        old = value.replace('2|1:0', '1|', 1)

        self.assertIsNone(session.decode(old, SECRET))

    def test_broken_length_field(self):
        value = session.encode(self.payload, SECRET)
        broken = value.replace('2|1:0|', '2|q:0|', 1)

        self.assertIsNone(session.decode(broken, SECRET))

    def test_another_cookie_name(self):
        value = session.encode(self.payload, SECRET, name='other')

        self.assertIsNone(session.decode(value, SECRET))


class GetUserTest(TestCase):

    def setUp(self):
        super().setUp()
        self.payload = session.encode_user(User())

    def _request(self, value=None):
        cookies = {} if value is None else {session.COOKIE_NAME: value}
        return SimpleNamespace(cookies=cookies)

    def test_no_cookie(self):
        self.assertIsNone(session.get_user(self._request()))

    def test_user_from_cookie(self):
        value = session.encode(self.payload, get_cookie_secret())

        user = session.get_user(self._request(value))

        self.assertEqual(User.id, user.id)
        self.assertEqual(User.email, user.email)
        self.assertEqual(User.username, user.username)

    def test_payload_is_not_json(self):
        value = session.encode(b'not json at all', get_cookie_secret())

        self.assertIsNone(session.get_user(self._request(value)))
