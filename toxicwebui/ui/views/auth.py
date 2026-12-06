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

"""Sign in, sign out."""

import urllib.parse

import toxicwebui

from fastapi import APIRouter, Request
from fastapi.responses import RedirectResponse

from toxiccommon.interfaces import UserInterface
from toxicwebui.ui import session
from toxicwebui.ui.config import get_cookie_secret
from toxicwebui.ui.templating import render

router = APIRouter()


@router.get('/login')
async def show_login(request: Request):
    if session.get_user(request):
        return RedirectResponse('/', status_code=303)

    context = {'error': request.query_params.get('error'),
               'version': toxicwebui.__version__}
    return render(request, 'login.html', context)


@router.post('/login')
async def do_login(request: Request):
    # the sign in form is urlencoded, so the standard library parses it and
    # the ui does not need python-multipart
    body = (await request.body()).decode('utf-8')
    form = dict(urllib.parse.parse_qsl(body))
    username_or_email = form.get('username_or_email', '')
    password = form.get('password', '')

    try:
        user = await UserInterface.authenticate(username_or_email, password)
    except Exception:
        # the master answers the same way for a wrong password and a
        # missing user, so both land on the same message
        return RedirectResponse('/login?error=1', status_code=303)

    value = session.encode(session.encode_user(user), get_cookie_secret())
    response = RedirectResponse('/', status_code=303)
    response.set_cookie(session.COOKIE_NAME, value,
                        max_age=session.COOKIE_MAX_AGE,
                        httponly=True, samesite='lax')
    return response


@router.get('/logout')
async def do_logout(request: Request):
    response = RedirectResponse('/login', status_code=303)
    response.delete_cookie(session.COOKIE_NAME)
    return response
