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

"""Changing the language of the interface.

The cookie is the same one the Tornado UI reads, so the choice follows the
user between the two.
"""

from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.responses import RedirectResponse

from toxicwebui.ui import i18n, session

LOCALE_MAX_AGE = 365 * 86400

# the languages the catalogues have, which are the ones the cookie accepts
CODES = {code for code, _ in i18n.available_locales()}

router = APIRouter()


def _safe_next(url):
    """Returns ``url`` when it is a path on this host, else the home page.

    The browser reads ``//host/path`` as a full URL, so it is refused too.
    """

    if not url.startswith('/') or url.startswith('//'):
        return '/'

    return url


def apply_locale(response, code):
    """Writes the locale cookie that ``code`` names on ``response``."""

    response.set_cookie(i18n.LOCALE_COOKIE, code, max_age=LOCALE_MAX_AGE,
                        samesite='lax')
    return response


@router.get('/locale/{code}')
async def set_locale(request: Request, code: str,
                     next_url: str = Query('/', alias='next')):
    # the language is part of the account, not something a visitor sets
    if session.get_user(request) is None:
        return RedirectResponse('/login', status_code=303)

    if code not in CODES:
        raise HTTPException(status_code=404, detail='Unknown locale')

    response = RedirectResponse(_safe_next(next_url), status_code=303)
    return apply_locale(response, code)
