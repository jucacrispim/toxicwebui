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

"""The settings of the interface and of the account."""

from fastapi import APIRouter, Request
from fastapi.responses import RedirectResponse

from toxiccommon.exceptions import NotEnoughPerms
from toxiccommon.interfaces import UserInterface
from toxiccore.exceptions import ToxicClientException
from toxicwebui.ui import i18n, session
from toxicwebui.ui.forms import read_form
from toxicwebui.ui.templating import render
from toxicwebui.ui.views import http_exception
from toxicwebui.ui.views.locale import CODES, apply_locale
from toxicwebui.ui.views.utils import login_response

router = APIRouter()

UI_URL = '/settings/ui'
USER_URL = '/settings/user'


def _ui_context(locale_code, error=None):
    """Returns what the ui settings page needs.

    The theme switch is not here: the theme lives in the browser, and
    ``theme.js`` reads the value from the stored one on the page load.
    """

    return {'locale': locale_code,
            'locales': i18n.available_locales(),
            'error': error}


def _user_context(user, error=None, saved=False):
    """Returns what the user settings page needs.

    The account card shows the two fields the session cookie carries. The
    cookie is what the page knows about the logged user, and a request to
    the master for the same two fields would be a request for nothing.
    """

    return {'account': {'username': getattr(user, 'username', '') or '',
                        'email': getattr(user, 'email', '') or ''},
            'error': error, 'saved': saved}


@router.get(UI_URL)
async def show_ui_settings(request: Request):
    """Shows the language and the theme of the interface."""

    user = session.get_user(request)
    if user is None:
        return login_response(request)

    return render(request, 'settings_ui.html',
                  _ui_context(i18n.get_locale(request)))


@router.post(UI_URL)
async def save_ui_settings(request: Request):
    """Saves the language of the interface.

    The page is written in the language it is served in, so the answer is
    the page again and not a line of json for a script to apply.
    """

    user = session.get_user(request)
    if user is None:
        return login_response(request)

    form = await read_form(request)
    code = form.get('locale', '')

    if code not in CODES:
        return render(request, 'settings_ui.html',
                      _ui_context(i18n.get_locale(request),
                                  'Unknown language.'),
                      status_code=400)

    response = RedirectResponse(UI_URL, status_code=303)
    return apply_locale(response, code)


@router.get(USER_URL)
async def show_user_settings(request: Request):
    """Shows the account of the logged user and the password form."""

    user = session.get_user(request)
    if user is None:
        return login_response(request)

    return render(request, 'settings_user.html',
                  _user_context(user, saved='saved' in request.query_params))


@router.post(USER_URL)
async def save_user_password(request: Request):
    """Changes the password of the logged user.

    The form asks for the current password twice over: once for the master
    to authenticate the change, once for the reader to not lock themselves
    out with a typo.
    """

    user = session.get_user(request)
    if user is None:
        return login_response(request)

    form = await read_form(request)
    current = form.get('current_password', '')
    new = form.get('new_password', '')
    confirm = form.get('confirm_password', '')

    error = None
    if not current or not new or not confirm:
        error = 'The three passwords are required.'
    elif new != confirm:
        error = 'The passwords do not match.'

    if error:
        return render(request, 'settings_user.html',
                      _user_context(user, error), status_code=400)

    try:
        await UserInterface.change_password(user, current, new)
    except NotEnoughPerms as exc:
        raise http_exception(exc) from exc
    except ToxicClientException:
        # a wrong current password and a master that did not answer the
        # authentication are the same failure in the hole, and the password
        # is the only thing of this form the master checks
        return render(request, 'settings_user.html',
                      _user_context(user, 'The current password is wrong.'),
                      status_code=400)

    return RedirectResponse('{}?saved=1'.format(USER_URL), status_code=303)
