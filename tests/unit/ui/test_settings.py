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

from unittest.mock import AsyncMock, patch

from toxiccommon.exceptions import NotEnoughPerms
from toxiccommon.interfaces import UserInterface
from toxiccore.exceptions import ToxicClientException
from tests.unit.ui.base import BaseViewTest, login_cookies
from toxicwebui.ui import i18n

UI_URL = '/settings/ui'
USER_URL = '/settings/user'


class UISettingsTest(BaseViewTest):

    def test_without_cookie(self):
        response = self.get(UI_URL)

        self.assertEqual(303, response.status_code)
        self.assertEqual('/login', response.headers['location'])

    def test_the_page(self):
        response = self.get(UI_URL, cookies=login_cookies())

        self.assertEqual(200, response.status_code)
        self.assertIn('id="locale"', response.text)
        self.assertIn('value="en_US"', response.text)
        self.assertIn('Português', response.text)
        self.assertIn('data-theme-switch', response.text)
        # url_for builds an absolute url, so the check is on the path
        self.assertIn('/settings/ui"', response.text)

    def test_the_current_locale_is_the_selected_one(self):
        cookies = dict(login_cookies(), ui_locale='pt_BR')

        response = self.get(UI_URL, cookies=cookies)

        self.assertIn('value="pt_BR" selected', response.text)
        self.assertNotIn('value="en_US" selected', response.text)

    def test_the_tabs_point_at_the_two_settings_pages(self):
        response = self.get(UI_URL, cookies=login_cookies())

        self.assertIn('/settings/ui"', response.text)
        self.assertIn('/settings/user"', response.text)
        self.assertIn('class="tab is-active"', response.text)

    def test_saves_the_language(self):
        response = self.post(UI_URL, {'locale': 'pt_BR'},
                             cookies=login_cookies())

        self.assertEqual(303, response.status_code)
        self.assertEqual(UI_URL, response.headers['location'])
        cookie = response.headers['set-cookie']
        self.assertIn('{}={}'.format(i18n.LOCALE_COOKIE, 'pt_BR'), cookie)
        self.assertIn('Max-Age', cookie)

    def test_an_unknown_language_is_a_400(self):
        response = self.post(UI_URL, {'locale': 'xx_XX'},
                             cookies=login_cookies())

        self.assertEqual(400, response.status_code)
        self.assertIn('Unknown language.', response.text)
        self.assertNotIn('set-cookie', response.headers)

    def test_a_post_without_cookie(self):
        response = self.post(UI_URL, {'locale': 'pt_BR'})

        self.assertEqual(303, response.status_code)
        self.assertEqual('/login', response.headers['location'])


class UserSettingsTest(BaseViewTest):

    form = {'current_password': '123', 'new_password': '456',
            'confirm_password': '456'}

    def test_without_cookie(self):
        response = self.get(USER_URL)

        self.assertEqual(303, response.status_code)
        self.assertEqual('/login', response.headers['location'])

    def test_the_page(self):
        response = self.get(USER_URL, cookies=login_cookies())

        self.assertEqual(200, response.status_code)
        self.assertIn('root@toxicbuild.local', response.text)
        self.assertIn('name="current_password"', response.text)
        self.assertIn('name="new_password"', response.text)
        self.assertIn('name="confirm_password"', response.text)
        self.assertIn('/settings/user"', response.text)

    def test_the_saved_message(self):
        response = self.get('{}?saved=1'.format(USER_URL),
                            cookies=login_cookies())

        self.assertIn('The password was changed.', response.text)

    def test_the_saved_message_is_not_there_by_default(self):
        response = self.get(USER_URL, cookies=login_cookies())

        self.assertNotIn('The password was changed.', response.text)

    def _post(self, data, cookies=None, error=None):
        changed = AsyncMock(return_value=True)
        if error:
            changed = AsyncMock(side_effect=error)

        with patch.object(UserInterface, 'change_password', changed):
            response = self.post(USER_URL, data,
                                 cookies=cookies if cookies is not None
                                 else login_cookies())

        self.changed = changed
        return response

    def test_a_post_without_cookie(self):
        response = self.post(USER_URL, self.form)

        self.assertEqual(303, response.status_code)
        self.assertEqual('/login', response.headers['location'])

    def test_changes_the_password(self):
        response = self._post(self.form)

        self.assertEqual(303, response.status_code)
        self.assertEqual('{}?saved=1'.format(USER_URL),
                         response.headers['location'])
        called = self.changed.call_args[0]
        self.assertEqual('root@toxicbuild.local', called[0].email)
        self.assertEqual(('123', '456'), called[1:])

    def test_an_empty_field_is_a_400(self):
        response = self._post(dict(self.form, new_password=''))

        self.assertEqual(400, response.status_code)
        self.assertIn('The three passwords are required.', response.text)
        self.assertFalse(self.changed.called)

    def test_a_confirmation_that_differs_is_a_400(self):
        response = self._post(dict(self.form, confirm_password='789'))

        self.assertEqual(400, response.status_code)
        self.assertIn('The passwords do not match.', response.text)
        self.assertFalse(self.changed.called)

    def test_a_wrong_current_password_is_a_400(self):
        # the hole answers a failed authentication as a generic failure,
        # and the current password is the only thing of this form it checks
        response = self._post(self.form, error=ToxicClientException())

        self.assertEqual(400, response.status_code)
        self.assertIn('The current password is wrong.', response.text)

    def test_a_refusal_of_the_hole_is_a_403(self):
        response = self._post(self.form, error=NotEnoughPerms())

        self.assertEqual(403, response.status_code)


class MenuLinksTest(BaseViewTest):

    def test_the_user_menu_opens_the_two_settings_pages(self):
        from toxiccommon.interfaces import RepositoryInterface

        with patch.object(RepositoryInterface, 'list',
                          AsyncMock(return_value=[])):
            response = self.get('/', cookies=login_cookies())

        self.assertIn('/settings/user"', response.text)
        self.assertIn('/settings/ui"', response.text)
