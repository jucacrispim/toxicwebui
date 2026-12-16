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

"""The notifications of a repository.

A notification is a plugin of the notifications server: Slack, email and a
custom webhook today. The server sends the schema of every plugin with the
values of the repository, and this view only paints them. The plugin list and
the fields are the server's, so a notification added there shows up here
without a line of python.
"""

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import JSONResponse, RedirectResponse

from toxiccommon.interfaces import NotificationInterface
from toxiccore.exceptions import ToxicClientException
from toxicwebui.ui import i18n, session
from toxicwebui.ui.forms import read_form_lists
from toxicwebui.ui.status import get_status
from toxicwebui.ui.templating import render
from toxicwebui.ui.views.repo_settings import _login, _wants_json
from toxicwebui.ui.views.utils import get_repo

router = APIRouter()

# the statuses the master puts in a notification message, in the order it
# orders them: 'running' when the buildset starts, and the final status of
# its builds when it finishes. A buildset without a config and one without
# builds are never started, so they never reach a notification. ``preparing``
# and ``pending`` belong to a build and a step, and the master only sends
# the buildset status
STATUSES = ('running', 'cancelled', 'exception', 'fail', 'warning',
            'success')

# the fields of the schema that configure the notification itself and not the
# plugin. Branches and statuses have a control of their own on the page
OWN_FIELDS = ('repository_id', 'branches', 'statuses')

UNAVAILABLE = 'The notifications server did not answer.'
REFUSED = 'The notifications server refused the configuration.'
REQUIRED = '%(field)s is required.'
NO_SUCH = 'There is no such notification.'


def _split(values):
    """Returns the names of a list field, comma separated or repeated.

    A branch input is one text field with commas and the statuses are check
    boxes, which send the same name once per box. Both end up as one list.
    """

    items = []
    for value in values or []:
        items.extend(part.strip() for part in value.split(',')
                     if part.strip())

    return items


def _count(t, values, singular, plural):
    """Returns the label of a list of branches or statuses."""

    if not values:
        return t('every {}'.format(singular))

    return t.ngettext('%(num)s ' + singular, '%(num)s ' + plural, len(values))


def _sub(t, enabled, branches, statuses):
    """Returns the line of the summary that says what triggers the plugin."""

    if not enabled:
        return t('not configured')

    return ' \u00b7 '.join([_count(t, branches, 'branch', 'branches'),
                            _count(t, statuses, 'status', 'statuses')])


def _value(schema):
    """Returns the value of a field as the text input shows it.

    A list field is a comma separated text field, like the branches, and a
    field the repository never configured has no value at all.
    """

    value = schema.get('value')
    if isinstance(value, list):
        return ', '.join(str(item) for item in value)

    return '' if value is None else str(value)


def _fields(notification):
    """Returns the fields of the plugin, in the order the server sent them.

    The schema carries the config of the notification itself and one entry
    per plugin field. An entry without a pretty name is an internal field of
    the document and has nothing to show.
    """

    fields = []
    for name, schema in vars(notification).items():
        if name.startswith('_') or name in OWN_FIELDS:
            continue
        if not isinstance(schema, dict) or not schema.get('pretty_name'):
            continue

        fields.append({'name': name,
                       'label': schema['pretty_name'],
                       'type': schema.get('type', 'string'),
                       'required': bool(schema.get('required')),
                       'value': _value(schema)})

    return fields


def _list_value(notification, name):
    """Returns the configured values of a list field of the notification."""

    schema = vars(notification).get(name)
    value = schema.get('value') if isinstance(schema, dict) else None

    if isinstance(value, str):
        return [value]

    return [str(item) for item in value or []]


def _status_picks(chosen):
    """Returns every status a buildset can have, marked with the chosen ones.

    The css status colours the pill, so the page draws a status with the
    same colour the waterfall uses for it.
    """

    chosen = set(chosen or [])
    picks = []
    for name in STATUSES:
        css, icon, label, _ = get_status(name)
        picks.append({'name': name, 'css': css, 'icon': icon,
                      'label': label, 'checked': name in chosen})

    return picks


def _notification(notification, t, full_name, error=None):
    """Returns what the template needs about one notification plugin."""

    enabled = bool(getattr(notification, 'enabled', False))
    branches = _list_value(notification, 'branches')
    statuses = _list_value(notification, 'statuses')
    name = notification.name
    fields = _fields(notification)

    return {'name': name,
            'title': getattr(notification, 'pretty_name', '') or name,
            'description': getattr(notification, 'description', '') or '',
            'enabled': enabled,
            'fields': fields,
            # the same rule the post uses: a required field with nothing in
            # it is a save the server would refuse, so the page renders the
            # button disabled and the script keeps it that way
            'ready': all(not field['required'] or field['value'].strip()
                         for field in fields),
            'branches': branches,
            'statuses': _status_picks(statuses),
            'sub': _sub(t, enabled, branches, statuses),
            'url': '/{}/notifications/{}'.format(full_name, name),
            'error': error}


def _find(notifications, name):
    """Returns the plugin called ``name``, or ``None``."""

    for notification in notifications:
        if notification.name == name:
            return notification

    return None


async def _load(repo):
    """Returns the schema of every plugin, or ``None`` when nobody answers.

    The notifications server is a service of its own. A page that shows the
    repository settings has to render with it down, so a failure here is a
    message and not a page of error.
    """

    try:
        return await NotificationInterface.list(repo.id)
    except (ToxicClientException, OSError):
        return None


def _config(notification, form):
    """Returns the config of the notification from the submitted form.

    The second value is the label of the first required field that came
    back empty, or ``None``. The labels come from the plugin schema, so the
    message names the field the reader sees.
    """

    config = {}
    missing = None

    for field in _fields(notification):
        values = form.get(field['name']) or ['']
        raw = values[-1].strip()
        if field['required'] and not raw:
            missing = missing or field['label']

        if field['type'] == 'list':
            config[field['name']] = _split([raw])
        else:
            config[field['name']] = raw

    config['branches'] = _split(form.get('branches'))
    config['statuses'] = _split(form.get('statuses'))
    return config, missing


def _context(notifications, full_name, error):
    """Returns the values every render of the page needs."""

    return {'repo': {'name': full_name.split('/')[-1],
                     'full_name': full_name},
            'notifications': notifications,
            'error': error,
            'settings_url': '/{}/settings'.format(full_name),
            'summary_url': '/{}'.format(full_name),
            'waterfall_url': '/{}/waterfall'.format(full_name),
            'notifications_url': '/{}/notifications'.format(full_name)}


async def _render(request, repo, owner, name, t, errors=None, error=None,
                  status=200):
    """Renders the notifications of one repository."""

    full_name = '{}/{}'.format(owner, name)
    schemas = await _load(repo)

    notifications = []
    if schemas is None:
        error = error or t(UNAVAILABLE)
    else:
        errors = errors or {}
        notifications = [_notification(notification, t, full_name,
                                       errors.get(notification.name))
                         for notification in schemas]

    return render(request, 'repo_notifications.html',
                  _context(notifications, full_name, error),
                  status_code=status)


def _answer(request, owner, name, t, enabled, branches, statuses):
    """Answers a save with json or with the page.

    The script paints the summary with the answer, and a form without
    javascript follows the redirect as every other page does.
    """

    if _wants_json(request):
        return JSONResponse({'enabled': enabled,
                             'sub': _sub(t, enabled, branches, statuses),
                             'label': t('Save changes') if enabled
                             else t('Enable')})

    return RedirectResponse('/{}/{}/notifications'.format(owner, name),
                            status_code=303)


async def _fail(request, repo, owner, name, t, msgid=REFUSED):
    """Answers an action the notifications server refused or did not take."""

    if _wants_json(request):
        return JSONResponse({'error': t(msgid)}, status_code=502)

    return await _render(request, repo, owner, name, t, error=t(msgid),
                         status=502)


async def _save(request, owner, name, notif_name, disable):
    """Enables, updates or disables one notification of the repository."""

    user = session.get_user(request)
    if user is None:
        return _login(request)

    repo = await get_repo(user, owner, name)
    t = i18n.translator(i18n.get_locale(request))

    schemas = await _load(repo)
    if schemas is None:
        return await _fail(request, repo, owner, name, t, UNAVAILABLE)

    notification = _find(schemas, notif_name)
    if notification is None:
        if _wants_json(request):
            return JSONResponse({'error': t(NO_SUCH)}, status_code=404)
        raise HTTPException(status_code=404)

    if disable:
        try:
            await NotificationInterface.disable(repo.id, notif_name)
        except (ToxicClientException, OSError):
            return await _fail(request, repo, owner, name, t)
        return _answer(request, owner, name, t, False, [], [])

    config, missing = _config(notification, await read_form_lists(request))
    if missing is not None:
        message = t(REQUIRED, field=t(missing))
        if _wants_json(request):
            return JSONResponse({'error': message}, status_code=400)
        return await _render(request, repo, owner, name, t,
                             errors={notif_name: message}, status=400)

    try:
        if getattr(notification, 'enabled', False):
            await NotificationInterface.update(repo.id, notif_name, **config)
        else:
            await NotificationInterface.enable(repo.id, notif_name, **config)
    except (ToxicClientException, OSError):
        return await _fail(request, repo, owner, name, t)

    return _answer(request, owner, name, t, True, config['branches'],
                   config['statuses'])


@router.get('/{owner}/{name}/notifications')
async def show_notifications(request: Request, owner: str, name: str):
    """Shows the notifications of one repository."""

    user = session.get_user(request)
    if user is None:
        return _login(request)

    repo = await get_repo(user, owner, name)
    t = i18n.translator(i18n.get_locale(request))
    return await _render(request, repo, owner, name, t)


@router.post('/{owner}/{name}/notifications/{notif_name}')
async def save_notification(request: Request, owner: str, name: str,
                            notif_name: str):
    """Enables or updates one notification of the repository."""

    return await _save(request, owner, name, notif_name, disable=False)


@router.post('/{owner}/{name}/notifications/{notif_name}/disable')
async def disable_notification(request: Request, owner: str, name: str,
                               notif_name: str):
    """Disables one notification of the repository."""

    return await _save(request, owner, name, notif_name, disable=True)
