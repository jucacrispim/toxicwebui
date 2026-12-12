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
from types import SimpleNamespace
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


class SecondsSinceTest(TestCase):

    def setUp(self):
        self.now = datetime.datetime(2026, 12, 6, 12, 0, 0)

    def test_not_a_datetime(self):
        self.assertIsNone(utils.seconds_since(None, now=self.now))
        self.assertIsNone(utils.seconds_since('', now=self.now))

    def test_naive(self):
        value = self.now - datetime.timedelta(minutes=2)

        self.assertEqual(120, utils.seconds_since(value, now=self.now))

    def test_aware(self):
        value = (self.now - datetime.timedelta(hours=1)).replace(
            tzinfo=datetime.timezone.utc)

        self.assertEqual(3600, utils.seconds_since(value, now=self.now))

    def test_now_defaults_to_the_clock(self):
        value = datetime.datetime.now(datetime.timezone.utc)

        returned = utils.seconds_since(value)

        self.assertEqual(0, returned)


class EpochTest(TestCase):

    def test_not_a_datetime(self):
        self.assertIsNone(utils.epoch(None))
        self.assertIsNone(utils.epoch(''))

    def test_naive_is_utc(self):
        value = datetime.datetime(2026, 12, 6, 12, 0, 0)
        expected = int(value.replace(
            tzinfo=datetime.timezone.utc).timestamp())

        self.assertEqual(expected, utils.epoch(value))

    def test_aware(self):
        value = datetime.datetime(2026, 12, 6, 12, 0, 0,
                                  tzinfo=datetime.timezone.utc)

        self.assertEqual(utils.epoch(value.replace(tzinfo=None)),
                         utils.epoch(value))


class FormatDurationTest(TestCase):

    def test_seconds(self):
        self.assertEqual('20s', utils.format_duration(20))

    def test_seconds_of_a_timedelta_string(self):
        self.assertEqual('4m 56s', utils.format_duration('0:04:56'))

    def test_hours(self):
        self.assertEqual('1h 30m', utils.format_duration('1:30:00'))

    def test_days(self):
        self.assertEqual('24h 0m', utils.format_duration('1 day, 0:00:00'))

    def test_float(self):
        self.assertEqual('1m 30s', utils.format_duration(90.7))

    def test_empty_string(self):
        self.assertEqual('', utils.format_duration(''))

    def test_a_string_that_is_not_a_duration(self):
        self.assertEqual('soon', utils.format_duration('soon'))

    def test_none(self):
        self.assertEqual('', utils.format_duration(None))


class FormatDatetimeTest(TestCase):

    def test_not_a_datetime(self):
        self.assertEqual('', utils.format_datetime(None))
        self.assertEqual('', utils.format_datetime(''))

    def test_naive(self):
        value = datetime.datetime(2026, 12, 6, 4, 12, 8)

        self.assertEqual('2026-12-06 04:12:08', utils.format_datetime(value))

    def test_aware_is_utc(self):
        tz = datetime.timezone(datetime.timedelta(hours=-3))
        value = datetime.datetime(2026, 12, 6, 4, 12, 8, tzinfo=tz)

        self.assertEqual('2026-12-06 07:12:08', utils.format_datetime(value))


class RunningSinceTest(TestCase):

    def test_finished(self):
        obj = SimpleNamespace(total_time='0:00:48', started=None)

        self.assertIsNone(utils.running_since(obj))

    def test_running_counts_from_the_start(self):
        started = datetime.datetime(2026, 12, 6, 12, 0, 0)
        obj = SimpleNamespace(total_time='', started=started)

        self.assertEqual(utils.epoch(started), utils.running_since(obj))


class DurationTextTest(TestCase):

    def test_finished(self):
        obj = SimpleNamespace(total_time='0:04:56', started=None)

        self.assertEqual('4m 56s', utils.duration_text(obj))

    def test_running_counts_from_the_start(self):
        started = utils._now() - datetime.timedelta(seconds=600)
        obj = SimpleNamespace(total_time='', started=started)

        self.assertEqual('10m 0s', utils.duration_text(obj))


class StatusTest(TestCase):

    def test_known_status(self):
        css_status, icon, label, plain = status.get_status('success')
        self.assertEqual(('success', 'check', 'passing', False),
                         (css_status, icon, label, plain))

    def test_plain_status(self):
        css_status, icon, label, plain = status.get_status('ready')
        self.assertEqual(('pending', 'dot', 'no builds', True),
                         (css_status, icon, label, plain))

    def test_pending_is_not_plain(self):
        # pending is queued and has its own colour, so the card shows a pill
        # like any other status
        css_status, icon, label, plain = status.get_status('pending')

        self.assertEqual(('pending', 'dot', 'pending', False),
                         (css_status, icon, label, plain))

    def test_unknown_status(self):
        returned = status.get_status('whatever')
        self.assertEqual(('pending', 'dot', 'whatever', False), returned)

    def test_no_status(self):
        returned = status.get_status(None)
        self.assertEqual(('pending', 'dot', 'unknown', False), returned)

    def test_cancelled_is_grey_not_exception(self):
        # somebody stopped the build, which is not an error of the build
        css_status, icon, label, plain = status.get_status('cancelled')

        self.assertEqual(('cancelled', 'x', 'cancelled', False),
                         (css_status, icon, label, plain))

    def test_css_statuses_have_a_rule(self):
        # the stylesheet is the other half of this mapping, and a status
        # without a rule there renders a pill with no colour
        css = (STATIC_DIR / 'style.css').read_text()

        for name in status.CSS_STATUSES:
            self.assertIn('[data-status="{}"]'.format(name), css)

        for css_status, _, _ in status.STATUS_MAP.values():
            self.assertIn(css_status, status.CSS_STATUSES)

    def test_every_status_has_a_colour(self):
        # a name in CSS_STATUSES without the variables renders a square with
        # no colour at all, which is how cancelled looked like exception
        css = (STATIC_DIR / 'style.css').read_text()

        for name in status.CSS_STATUSES:
            self.assertIn('--st-{}:'.format(name), css)
            self.assertIn('--st-{}-bg:'.format(name), css)
