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

"""What every view test needs: a client and a logged session cookie."""

from types import SimpleNamespace
from unittest import TestCase

from fastapi.testclient import TestClient

from toxicwebui.ui import session
from toxicwebui.ui.app import create_app
from toxicwebui.ui.config import get_cookie_secret


def make_user():
    return SimpleNamespace(id='5b7a125d0f0f15440f7256dd',
                           email='root@toxicbuild.local', username='root')


def login_cookies():
    value = session.encode(session.encode_user(make_user()),
                           get_cookie_secret())
    return {session.COOKIE_NAME: value}


class BaseViewTest(TestCase):

    def setUp(self):
        super().setUp()
        self.app = create_app()

    def client(self, cookies=None):
        return TestClient(self.app, follow_redirects=False,
                          cookies=cookies or {})

    def get(self, url, cookies=None):
        return self.client(cookies).get(url)

    def post(self, url, data=None, cookies=None):
        return self.client(cookies).post(url, data=data or {})
