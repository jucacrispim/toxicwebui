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

"""The FastAPI application.

It is a plain ASGI app: server rendered pages, one document per URL, and the
cross document view transitions do the rest in the browser.
"""

from fastapi import FastAPI
from starlette.exceptions import HTTPException as StarletteHTTPException

from toxicwebui.ui import templating
from toxicwebui.ui.config import get_settings
from toxicwebui.ui.staticfiles import ThemeStaticFiles
from toxicwebui.ui.templating import STATIC_URL
from toxicwebui.utils import timing, timing_start
from toxicwebui.ui.views import (auth, build, cancel, locale, manage, repo,
                                 repo_notifications, repo_settings, repos,
                                 settings, slaves, waterfall)

# the pages are documents, so an error is a page too
ERROR_MESSAGES = {403: 'You are not allowed to see this page.',
                  404: 'Page not found.'}


def create_app():
    """Returns the application, with the settings already loaded."""

    get_settings()
    templating.setup()

    app = FastAPI(title='ToxicBuild', docs_url=None, redoc_url=None)

    @app.middleware('http')
    async def log_request_time(request, call_next):
        mark = timing_start()
        response = await call_next(request)
        timing(mark, '{} {} {}'.format(request.method, request.url.path,
                                       response.status_code))
        return response

    app.mount(STATIC_URL, ThemeStaticFiles(templating.static_dirs()),
              name='static')
    app.include_router(auth.router)
    app.include_router(locale.router)
    # before the repo one: /repository/add is two segments and would be a
    # repository called add, owned by repository
    app.include_router(repo_settings.router)
    # after the repo_settings one: the notifications of a repository are the
    # page the tab of the settings goes to
    app.include_router(repo_notifications.router)
    # before the repo one: /settings/repositories and /settings/slaves are two
    # segments and would be a repository owned by settings
    app.include_router(manage.router)
    app.include_router(slaves.router)
    # the pages of the settings of the interface and of the account are two
    # segments as well, and /settings/ui would be a repository of the owner
    # settings
    app.include_router(settings.router)
    # after the locale one: the two segments of /{owner}/{name} match
    # /locale/{code} as well, and the first route wins
    app.include_router(repo.router)
    app.include_router(repos.router)
    app.include_router(waterfall.router)
    app.include_router(build.router)
    app.include_router(cancel.router)

    @app.exception_handler(StarletteHTTPException)
    async def render_error(request, exc):
        message = ERROR_MESSAGES.get(exc.status_code, str(exc.detail))
        return templating.render(request, 'error.html',
                                 {'status': exc.status_code,
                                  'message': message},
                                 status_code=exc.status_code)

    return app
