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

"""The settings module, created on first use.

The settings file is loaded from disk by :class:`toxiccore.conf.Settings`,
so the module is ``None`` until ``create_settings`` runs. Everything that
needs a setting goes through here.
"""

import toxicwebui

from toxiccommon.interfaces import BaseInterface


def get_settings():
    """Returns the settings module, loading it on the first call."""

    if toxicwebui.settings is None:
        toxicwebui.create_settings()

    settings = toxicwebui.settings
    # the interfaces reach the hole with these settings, and they are read
    # at call time, so this has to happen before the first request
    BaseInterface.settings = settings
    return settings


def get_cookie_secret():
    """Returns the secret used to sign the session cookie."""

    return get_settings().TORNADO_OPTS['cookie_secret']
