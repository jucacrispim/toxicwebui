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
from unittest.mock import patch

import toxicwebui

from toxiccommon.interfaces import BaseInterface
from toxicwebui.ui import config


class GetSettingsTest(TestCase):

    def test_loads_the_settings_on_the_first_call(self):
        with patch.object(toxicwebui, 'settings', None):
            settings = config.get_settings()

        self.assertIsNotNone(settings)
        self.assertIs(settings, BaseInterface.settings)

    def test_cookie_secret(self):
        settings = config.get_settings()

        self.assertEqual(settings.TORNADO_OPTS['cookie_secret'],
                         config.get_cookie_secret())
