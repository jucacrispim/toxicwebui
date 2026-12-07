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

"""Template rendering for every page.

Each view returns a whole document, so ``render`` takes the request and
builds the context with the logged user already in it.

A theme is a directory with the files it wants to change. The directories in
``TEMPLATE_DIRS`` are searched in order and the package templates come last,
so a theme that ships only ``repos.html`` still gets ``base.html`` from here.
The list is read when the app is created. Changing the setting needs a
restart, which ``--reload`` does for you.
"""

import os
from pathlib import Path

from fastapi.templating import Jinja2Templates
from jinja2 import FileSystemLoader
from markupsafe import Markup

from toxicwebui.ui import i18n, session
from toxicwebui.ui.config import get_settings
from toxicwebui.ui.status import STATUS_MAP, get_status

HERE = Path(__file__).resolve().parent
STATIC_DIR = HERE / 'static'
STATIC_URL = '/static'
TEMPLATE_DIR = HERE / 'templates'

# the scripts every page loads, in the order they depend on each other. The
# last one is the navigation shim: it stays out of the way by reading
# ev.defaultPrevented, and listeners of the document run in the order they
# were registered, so it has to come after the handlers.
SCRIPTS = ('js/ui.js', 'js/theme.js', 'js/repos.js', 'js/waterfall.js',
           'js/stream.js', 'js/repos-stream.js', 'js/actions.js',
           'js/navigation.js')

# the sprite every icon points at, versioned in setup()
_SPRITE = {'url': '{}/sprite.svg'.format(STATIC_URL)}


def sprite_url():
    """Returns the url every icon is drawn from.

    The url carries the mtime of the file. Without it a browser keeps the
    sprite it cached and an icon added in an upgrade never shows up, which
    looks like a missing symbol in the page.
    """

    return _SPRITE['url']


def icon(name):
    """Returns the markup for one icon of the sprite.

    The sprite is a stack of ``<symbol>``, so every icon is a ``<use>``
    pointing at the file. Passing the name here keeps the path in one place.
    """

    return Markup('<svg class="icon" aria-hidden="true">'
                  '<use href="{}#{}"/></svg>'.format(sprite_url(), name))


def transition_name(name):
    """Returns a value usable as a ``view-transition-name``.

    The name is a CSS identifier, so a repository called ``juca/tupi``
    would break the rule.
    """

    return ''.join(c if c.isalnum() else '-' for c in name)


def _sprite_in(dirs):
    """Returns the versioned url of the first sprite in ``dirs``."""

    for directory in dirs:
        path = Path(directory) / 'sprite.svg'
        if path.exists():
            return '{}/sprite.svg?v={}'.format(STATIC_URL,
                                               int(path.stat().st_mtime))

    return '{}/sprite.svg'.format(STATIC_URL)


def _use_sprite(dirs):
    """Points the icons at the sprite of ``dirs`` and returns its url."""

    _SPRITE['url'] = _sprite_in(dirs)
    return _SPRITE['url']


def _paths(values):
    """Returns ``values`` as paths, in order, without duplicates."""

    paths = []
    for value in values:
        path = Path(os.fspath(value))
        if path not in paths:
            paths.append(path)

    return paths


def _lookup_paths(setting, default):
    """Returns the setting directories with ``default`` at the end."""

    paths = _paths(getattr(get_settings(), setting, None) or [])
    if default not in paths:
        paths.append(default)

    return paths


def template_dirs():
    """Returns the directories searched for a template, first match wins."""

    return _lookup_paths('TEMPLATE_DIRS', TEMPLATE_DIR)


def static_dirs():
    """Returns the directories searched for a static file, first match wins."""

    return _lookup_paths('STATIC_DIRS', STATIC_DIR)


def build(dirs):
    """Returns the Jinja environment that looks templates up in ``dirs``."""

    env = Jinja2Templates(directory=[str(d) for d in dirs])
    env.env.filters['transition_name'] = transition_name
    env.env.globals['icon'] = icon
    env.env.globals['static_url'] = STATIC_URL
    env.env.globals['sprite_url'] = sprite_url()
    env.env.globals['scripts'] = lambda: SCRIPTS
    return env


_use_sprite([STATIC_DIR])
templates = build([TEMPLATE_DIR])


def setup():
    """Points the templates at the directories the settings ask for.

    The environment is the same one every view already holds, so only the
    loader changes. The template cache belongs to the old directories and
    has to go, otherwise a theme that reuses a name renders the package file.
    """

    templates.env.loader = FileSystemLoader(
        [str(d) for d in template_dirs()])
    templates.env.cache.clear()
    # a theme may ship its own sprite, so this follows the same directories
    templates.env.globals['sprite_url'] = _use_sprite(static_dirs())
    return templates


def render(request, template, context, status_code=200):
    """Renders ``template`` with the logged user in the context.

    Every page needs the same three things, so they come from here and not
    from each view: the user, the ``t`` callable and the locale. The status
    map goes along because the script paints the squares of the waterfall
    too, and two copies of that table would drift.
    """

    payload = dict(context)
    locale = i18n.get_locale(request)
    t = i18n.translator(locale)
    payload['user'] = session.get_user(request)
    payload['locale'] = locale
    payload['locales'] = i18n.available_locales()
    payload['html_lang'] = i18n.html_lang(locale)
    payload['t'] = t
    payload['status_map'] = status_map(t)
    return templates.TemplateResponse(request, template, payload,
                                      status_code=status_code)


def status_map(t):
    """Returns the status table as json, with the labels translated."""

    mapped = {}
    for name, (css_status, icon, label) in STATUS_MAP.items():
        mapped[name] = [css_status, icon, str(t(label)), get_status(name)[3]]

    return mapped
