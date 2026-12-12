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

"""The pages of the ui.

The three pages that read a repository through the hole answer the same
status for the same refusal, so the mapping lives here instead of in each
one.
"""

from fastapi import HTTPException

from toxiccommon.exceptions import NotEnoughPerms, RepositoryDoesNotExist

STATUS_FOR = {RepositoryDoesNotExist: 404, NotEnoughPerms: 403}


def http_exception(exc):
    """Returns the page status of a refusal from the hole.

    A repository that does not exist and one the user cannot read are the
    same news to the reader, and both are pages and not details: the error
    handler of the app renders them.
    """

    return HTTPException(status_code=STATUS_FOR[type(exc)])
