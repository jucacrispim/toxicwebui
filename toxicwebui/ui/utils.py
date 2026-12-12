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

"""Small computations the templates should not carry."""

import datetime
import re

from toxicwebui.ui import i18n

_UNITS = ((365 * 86400, 'year'), (30 * 86400, 'month'), (7 * 86400, 'week'),
          (86400, 'day'), (3600, 'hour'), (60, 'minute'))

# what str(timedelta) produces, days included
_DURATION_RE = re.compile(r'^(?:(\d+) days?, )?(\d+):(\d{2}):(\d{2})$')


def _now():
    return datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)


def seconds_since(value, now=None):
    """Returns how many seconds passed since ``value``, or ``None``."""

    if not isinstance(value, datetime.datetime):
        return None

    if value.tzinfo:
        value = value.astimezone(datetime.timezone.utc).replace(tzinfo=None)

    return int(((now or _now()) - value).total_seconds())


def epoch(value):
    """Returns ``value`` as seconds since the epoch, or ``None``.

    The interfaces turn the hole's strings into naive datetimes that are
    already in UTC, which is what makes the replacement here correct.
    """

    if not isinstance(value, datetime.datetime):
        return None

    if value.tzinfo:
        value = value.astimezone(datetime.timezone.utc).replace(tzinfo=None)

    return int(value.replace(tzinfo=datetime.timezone.utc).timestamp())


def _duration_seconds(value):
    """Returns the seconds in a ``H:MM:SS`` string, or ``None``."""

    match = _DURATION_RE.match(value)
    if match is None:
        return None

    days, hours, minutes, seconds = (int(g or 0) for g in match.groups())
    return days * 86400 + hours * 3600 + minutes * 60 + seconds


def format_duration(value):
    """Returns a duration as text, like ``4m 56s``.

    The repository list sends seconds and every build sends a ``H:MM:SS``
    string, so both shapes have to land here.
    """

    if isinstance(value, str):
        seconds = _duration_seconds(value)
        if seconds is None:
            return value
    elif isinstance(value, (int, float)):
        seconds = int(value)
    else:
        return ''

    if seconds < 60:
        return '{}s'.format(seconds)

    minutes, seconds = divmod(seconds, 60)
    if minutes < 60:
        return '{}m {}s'.format(minutes, seconds)

    hours, minutes = divmod(minutes, 60)
    return '{}h {}m'.format(hours, minutes)


def format_datetime(value):
    """Returns ``value`` as text, like ``2026-12-06 04:12:08``."""

    if not isinstance(value, datetime.datetime):
        return ''

    if value.tzinfo:
        value = value.astimezone(datetime.timezone.utc).replace(tzinfo=None)

    return value.strftime('%Y-%m-%d %H:%M:%S')


def running_since(obj):
    """Returns when ``obj`` started, if it has not finished yet.

    The page ticks this value in the browser, so it has to be an absolute
    instant and not the duration the page was rendered with. ``total_time``
    is what marks the end, and it is empty while the obj runs.
    """

    if getattr(obj, 'total_time', None):
        return None

    return epoch(getattr(obj, 'started', None))


def duration_text(obj):
    """Returns the duration of ``obj`` as text.

    A running build or buildset has no ``total_time``, so it counts from
    ``started`` and the browser keeps counting.
    """

    if getattr(obj, 'total_time', None):
        return format_duration(obj.total_time)

    return format_duration(seconds_since(getattr(obj, 'started', None)))


def humanize(value, now=None, t=None):
    """Returns how long ago ``value`` was, like ``12 minutes ago``.

    The hole sends every datetime as a string and the interfaces turn them
    into naive datetimes, so a string here means the field was empty.
    """

    t = t or i18n.DEFAULT_TRANSLATOR

    if not isinstance(value, datetime.datetime):
        return ''

    if value.tzinfo:
        value = value.astimezone(datetime.timezone.utc).replace(tzinfo=None)

    seconds = int(((now or _now()) - value).total_seconds())

    for size, name in _UNITS:
        if seconds >= size:
            return t.ngettext('%(num)s {} ago'.format(name),
                              '%(num)s {}s ago'.format(name),
                              seconds // size)

    return t('just now')
