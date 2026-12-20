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

"""Static files from a list of directories.

A theme ships its own ``style.css`` and keeps everything else from the
package. Starlette already walks every directory it knows in order, so the
only thing to change here is where that list comes from.
"""

import os

from starlette.staticfiles import StaticFiles


def _cache_control(path):
    """Returns the cache header for one file.

    The fonts are named after their hash by Google Fonts and never change,
    so they can be kept forever. Everything else is revalidated by etag.
    """

    if str(path).startswith('fonts/') and str(path).endswith('.woff2'):
        return 'public, max-age=31536000, immutable'

    return 'no-cache'


class ThemeStaticFiles(StaticFiles):

    """Serves a file from the first directory that has it."""

    def __init__(self, directories):
        self.dirs = [os.fspath(d) for d in directories]
        # the first directory is only the value Starlette stores in
        # ``self.directory``, the lookup uses the whole list
        super().__init__(directory=self.dirs[0], check_dir=False)

    def get_directories(self, directory=None, packages=None):
        return list(self.dirs)

    async def check_config(self):
        """Does nothing: a missing directory is not an error here.

        Starlette refuses the request when ``self.directory`` does not
        exist. This class serves a list of directories, and a theme that is
        not there falls back to the package one.
        """

    async def get_response(self, path, scope):
        """Adds the cache header of the file to the answer.

        Without it the browser keeps the file and decides on its own when
        to check: it answers from memory and a css or js changed in an
        upgrade shows up a visit later. ``no-cache`` is not ``no-store``, so
        the file is kept and the etag makes the next answer a 304. The fonts
        are the exception, see :func:`_cache_control`.
        """

        response = await super().get_response(path, scope)
        response.headers.setdefault('Cache-Control', _cache_control(path))
        return response
