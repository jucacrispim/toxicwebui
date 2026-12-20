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

"""Cancelling a build or the builds of a buildset.

The master has no cancel_buildset route: the hole cancels a build by uuid
under a repository, so the buildset is one loop over the builds that are
still pending or running. Both answers are json because the pages ask with
fetch, the same way the rerun of the waterfall does.
"""

import asyncio

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from toxiccommon.exceptions import NotEnoughPerms, RepositoryDoesNotExist
from toxiccommon.interfaces import (BuildInterface, BuildSetInterface,
                                    RepositoryInterface)
from toxiccore.exceptions import ToxicClientException
from toxicwebui.ui import session
from toxicwebui.ui.status import CANCELLABLE
from toxicwebui.ui.views.utils import repository_full_name

router = APIRouter()


def _json_error(status, message):
    """Returns the error body the script reads."""

    return JSONResponse({'detail': message}, status_code=status)


async def _repo(user, full_name):
    """Returns the repository of the path, or raises the refusal."""

    return await RepositoryInterface.get(user, repo_name_or_id=full_name)


@router.post('/{owner}/{name}/build/{uuid}/cancel')
async def cancel_build(request: Request, owner: str, name: str, uuid: str):
    """Cancels one build of the repository the path names.

    The hole cancels a build by uuid under the repository of the url and
    does not check that the build belongs to it, so the check is here: a
    link with another repository in the path would stop a build of a
    repository the page does not show.
    """

    user = session.get_user(request)
    if user is None:
        return _json_error(401, 'Not signed in')

    full_name = '{}/{}'.format(owner, name)
    try:
        build = await BuildInterface.get(user, uuid)
    except NotEnoughPerms:
        return _json_error(403, 'Not enough permissions')
    except ToxicClientException:
        # an unknown uuid and a broken request look the same from here
        return _json_error(404, 'Build not found')

    if repository_full_name(getattr(build, 'repository', None)) != full_name:
        return _json_error(404, 'Build not found')

    if getattr(build, 'status', None) not in CANCELLABLE:
        return {'cancelled': 0}

    try:
        repo = await _repo(user, full_name)
        await repo.cancel_build(uuid)
    except (RepositoryDoesNotExist, ToxicClientException):
        return _json_error(502, 'Repository is not available')
    except NotEnoughPerms:
        return _json_error(403, 'Not enough permissions')

    return {'cancelled': 1}


@router.post('/{owner}/{name}/buildset/{buildset_id}/cancel')
async def cancel_buildset(request: Request, owner: str, name: str,
                          buildset_id: str):
    """Cancels every build of a buildset that is pending or running."""

    user = session.get_user(request)
    if user is None:
        return _json_error(401, 'Not signed in')

    full_name = '{}/{}'.format(owner, name)
    try:
        buildset = await BuildSetInterface.get(user, buildset_id)
    except NotEnoughPerms:
        return _json_error(403, 'Not enough permissions')
    except ToxicClientException:
        return _json_error(404, 'Buildset not found')

    repository = getattr(buildset, 'repository', None)
    if repository_full_name(repository) != full_name:
        return _json_error(404, 'Buildset not found')

    builds = [build for build in getattr(buildset, 'builds', None) or []
              if getattr(build, 'status', None) in CANCELLABLE]
    if not builds:
        return {'cancelled': 0}

    try:
        repo = await _repo(user, full_name)
    except (RepositoryDoesNotExist, ToxicClientException):
        return _json_error(502, 'Repository is not available')
    except NotEnoughPerms:
        return _json_error(403, 'Not enough permissions')

    # one failed build leaves the others cancelled, and the count says how
    # many the hole accepted
    results = await asyncio.gather(
        *(repo.cancel_build(str(build.uuid)) for build in builds),
        return_exceptions=True)

    cancelled = sum(1 for result in results
                    if not isinstance(result, Exception))
    return {'cancelled': cancelled}
