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

"""What the views that read or turn on a repository share."""

from toxiccommon.exceptions import NotEnoughPerms, RepositoryDoesNotExist
from toxiccommon.interfaces import RepositoryInterface
from toxicwebui.ui.views import http_exception

REFUSALS = (RepositoryDoesNotExist, NotEnoughPerms)


async def get_repo(user, owner, name):
    """Returns the repository the path names, or raises the page status.

    The crumb and the title of a page say owner/name, and a link that lands
    with another name would show one repository under the heading of the
    other.
    """

    full_name = '{}/{}'.format(owner, name)
    try:
        repo = await RepositoryInterface.get(user, repo_name_or_id=full_name)
    except REFUSALS as exc:
        raise http_exception(exc) from exc

    if getattr(repo, 'full_name', None) not in (None, full_name):
        raise http_exception(RepositoryDoesNotExist())

    return repo


async def set_enabled(repo, enabled):
    """Turns ``repo`` on or off and calls the hole only when it changes."""

    try:
        if enabled and not repo.enabled:
            await repo.enable()
        elif not enabled and repo.enabled:
            await repo.disable()
    except NotEnoughPerms as exc:
        raise http_exception(exc) from exc
