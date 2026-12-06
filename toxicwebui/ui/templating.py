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
"""

from pathlib import Path

from fastapi.templating import Jinja2Templates
from markupsafe import Markup

from toxicwebui.ui import i18n, session

HERE = Path(__file__).resolve().parent
STATIC_DIR = HERE / 'static'
STATIC_URL = '/static'
TEMPLATE_DIR = HERE / 'templates'

templates = Jinja2Templates(directory=str(TEMPLATE_DIR))


def icon(name):
    """Returns the markup for one icon of the sprite.

    The sprite is a stack of ``<symbol>``, so every icon is a ``<use>``
    pointing at the file. Passing the name here keeps the path in one place.
    """

    return Markup('<svg class="icon" aria-hidden="true">'
                  '<use href="{}/sprite.svg#{}"/></svg>'.format(
                      STATIC_URL, name))


def transition_name(name):
    """Returns a value usable as a ``view-transition-name``.

    The name is a CSS identifier, so a repository called ``juca/tupi``
    would break the rule.
    """

    return ''.join(c if c.isalnum() else '-' for c in name)


templates.env.filters['transition_name'] = transition_name
templates.env.globals['icon'] = icon
templates.env.globals['static_url'] = STATIC_URL


def render(request, template, context, status_code=200):
    """Renders ``template`` with the logged user in the context.

    Every page needs the same three things, so they come from here and not
    from each view: the user, the ``t`` callable and the locale.
    """

    payload = dict(context)
    locale = i18n.get_locale(request)
    payload['user'] = session.get_user(request)
    payload['locale'] = locale
    payload['locales'] = i18n.available_locales()
    payload['html_lang'] = i18n.html_lang(locale)
    payload['t'] = i18n.translator(locale)
    return templates.TemplateResponse(request, template, payload,
                                      status_code=status_code)
