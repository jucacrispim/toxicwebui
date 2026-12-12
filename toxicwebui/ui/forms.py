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

"""Form bodies, read without python-multipart.

Starlette refuses to parse a form when ``python-multipart`` is missing, and
it refuses for an urlencoded body too. The ui sends no file upload, so the
standard library does the work and the package stays a small dependency.
"""

import urllib.parse


async def read_form(request, keep_blank=False):
    """Returns the urlencoded body of ``request`` as a dict.

    An empty value is dropped, so ``{'builder': ''}`` is the same as a
    missing key here. ``keep_blank`` keeps it: an environment variable with
    an empty value is a value, and a form that adds one carries ``FOO=``.
    """

    body = (await request.body()).decode('utf-8')
    return dict(urllib.parse.parse_qsl(body,
                                       keep_blank_values=keep_blank))
