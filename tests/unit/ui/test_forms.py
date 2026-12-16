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

from unittest import TestCase

from tests import async_test
from toxicwebui.ui.forms import read_form, read_form_lists


class FakeRequest:

    def __init__(self, body):
        self._body = body

    async def body(self):
        return self._body


class ReadFormTest(TestCase):

    @async_test
    async def test_pairs(self):
        request = FakeRequest(b'a=1&b=2')

        returned = await read_form(request)

        self.assertEqual({'a': '1', 'b': '2'}, returned)

    @async_test
    async def test_urlencoded_characters(self):
        request = FakeRequest(b'named_tree=fix%2Fsymlink&branch=a+b')

        returned = await read_form(request)

        self.assertEqual({'named_tree': 'fix/symlink', 'branch': 'a b'},
                         returned)

    @async_test
    async def test_empty_body(self):
        request = FakeRequest(b'')

        returned = await read_form(request)

        self.assertEqual({}, returned)

    @async_test
    async def test_empty_value_is_dropped(self):
        request = FakeRequest(b'builder=')

        returned = await read_form(request)

        self.assertEqual({}, returned)

    @async_test
    async def test_keep_blank(self):
        # an environment variable with an empty value is a value
        request = FakeRequest(b'key=GOFLAGS&value=')

        returned = await read_form(request, keep_blank=True)

        self.assertEqual({'key': 'GOFLAGS', 'value': ''}, returned)


class ReadFormListsTest(TestCase):

    @async_test
    async def test_repeated_names_are_kept(self):
        # a form of checkboxes sends the same name once per checked box
        request = FakeRequest(b'statuses=success&statuses=fail&name=slack')

        returned = await read_form_lists(request)

        self.assertEqual({'statuses': ['success', 'fail'],
                          'name': ['slack']}, returned)

    @async_test
    async def test_empty_values_are_kept(self):
        request = FakeRequest(b'branches=&statuses=')

        returned = await read_form_lists(request)

        self.assertEqual({'branches': [''], 'statuses': ['']}, returned)

    @async_test
    async def test_empty_body(self):
        request = FakeRequest(b'')

        returned = await read_form_lists(request)

        self.assertEqual({}, returned)
