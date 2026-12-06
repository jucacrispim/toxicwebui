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

from toxicwebui.ui import i18n

_UNITS = ((365 * 86400, 'year'), (30 * 86400, 'month'), (7 * 86400, 'week'),
          (86400, 'day'), (3600, 'hour'), (60, 'minute'))


def _now():
    return datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)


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
