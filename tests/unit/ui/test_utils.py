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

import datetime
from pathlib import Path
from unittest import TestCase

from toxicwebui.ui import i18n, status, utils

STATIC_DIR = Path(__file__).parents[3] / 'toxicwebui' / 'ui' / 'static'


class HumanizeTest(TestCase):

    def setUp(self):
        self.now = datetime.datetime(2026, 12, 6, 12, 0, 0)

    def _humanize(self, **delta):
        value = self.now - datetime.timedelta(**delta)
        return utils.humanize(value, now=self.now)

    def test_nothing(self):
        self.assertEqual('', utils.humanize(None, now=self.now))
        self.assertEqual('', utils.humanize('', now=self.now))

    def test_just_now(self):
        self.assertEqual('just now', self._humanize(seconds=30))

    def test_minutes(self):
        self.assertEqual('12 minutes ago', self._humanize(minutes=12))
        self.assertEqual('1 minute ago', self._humanize(minutes=1))

    def test_hours(self):
        self.assertEqual('3 hours ago', self._humanize(hours=3))

    def test_days(self):
        self.assertEqual('2 days ago', self._humanize(days=2))

    def test_weeks_win_over_days(self):
        self.assertEqual('2 weeks ago', self._humanize(days=14))

    def test_aware_datetime(self):
        value = (self.now - datetime.timedelta(hours=2)).replace(
            tzinfo=datetime.timezone.utc)

        returned = utils.humanize(value, now=self.now)

        self.assertEqual('2 hours ago', returned)

    def test_translated(self):
        t = i18n.translator('pt_BR')
        value = self.now - datetime.timedelta(minutes=12)

        returned = utils.humanize(value, now=self.now, t=t)

        self.assertEqual('há 12 minutos', returned)

    def test_now_defaults_to_the_clock(self):
        value = datetime.datetime.now(datetime.timezone.utc)
        value = value.replace(tzinfo=None) - datetime.timedelta(seconds=150)

        returned = utils.humanize(value)

        self.assertEqual('2 minutes ago', returned)


class StatusTest(TestCase):

    def test_known_status(self):
        css_status, icon, label, plain = status.get_status('success')
        self.assertEqual(('success', 'check', 'passing', False),
                         (css_status, icon, label, plain))

    def test_plain_status(self):
        css_status, icon, label, plain = status.get_status('ready')
        self.assertEqual(('pending', 'dot', 'no builds', True),
                         (css_status, icon, label, plain))

    def test_unknown_status(self):
        css_status, icon, label, plain = status.get_status('whatever')
        self.assertEqual('pending', css_status)
        self.assertEqual('whatever', label)
        self.assertFalse(plain)

    def test_no_status(self):
        css_status, icon, label, plain = status.get_status(None)
        self.assertEqual('pending', css_status)

    def test_css_statuses_have_a_rule(self):
        # the stylesheet is the other half of this mapping, and a status
        # without a rule there renders a pill with no colour
        css = (STATIC_DIR / 'style.css').read_text()

        for name in status.CSS_STATUSES:
            self.assertIn('[data-status="{}"]'.format(name), css)

        for css_status, _, _ in status.STATUS_MAP.values():
            self.assertIn(css_status, status.CSS_STATUSES)
