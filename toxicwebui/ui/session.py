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

"""Session cookies, in the format the Tornado UI writes.

A cookie carries no port, so both UIs on the same host see the same
``toxicui`` cookie. Reading and writing the exact bytes
``tornado.web.create_signed_value`` produces is what keeps a login made in
one of them valid in the other while the rewrite runs.

The format is documented in ``tornado/web.py``: ``2|``, then length
prefixed fields (key version, timestamp, name, value), then an HMAC-SHA256
of everything before the signature.
"""

import base64
import hashlib
import hmac
import json
import time

from toxiccommon.interfaces import UserInterface

COOKIE_NAME = 'toxicui'
COOKIE_MAX_AGE = 31 * 86400


def _sign(secret, chunk):
    mac = hmac.new(secret.encode('utf-8'), chunk, hashlib.sha256)
    return mac.hexdigest().encode('utf-8')


def _field(value):
    return b'%d:%s' % (len(value), value)


def _consume_field(rest):
    """Splits one length prefixed field off ``rest``."""

    length, _, rest = rest.partition(b':')
    n = int(length)
    return rest[:n], rest[n + 1:]


def encode(value, secret, name=COOKIE_NAME):
    """Returns the cookie value Tornado writes for ``value``."""

    timestamp = str(int(time.time())).encode('utf-8')
    payload = base64.b64encode(value)
    signed = b'|'.join([b'2', _field(b'0'), _field(timestamp),
                        _field(name.encode('utf-8')), _field(payload), b''])
    return (signed + _sign(secret, signed)).decode('ascii')


def decode(value, secret, name=COOKIE_NAME, max_age_days=31):
    """Returns the cookie payload, or ``None`` when it does not verify."""

    if not value:
        return None

    raw = value.encode('utf-8')
    if not raw.startswith(b'2|'):
        return None

    try:
        rest = raw[2:]
        _, rest = _consume_field(rest)          # key version
        timestamp, rest = _consume_field(rest)
        cookie_name, rest = _consume_field(rest)
        payload, signature = _consume_field(rest)
    except ValueError:
        return None

    signature_of = raw[:-len(signature)]
    if not hmac.compare_digest(signature, _sign(secret, signature_of)):
        return None
    if cookie_name != name.encode('utf-8'):
        return None
    if int(timestamp) < time.time() - max_age_days * 86400:
        return None

    return base64.b64decode(payload)


def encode_user(user):
    """Returns the payload the Tornado UI stores for a logged user."""

    data = {'id': str(user.id), 'email': user.email,
            'username': user.username}
    return base64.encodebytes(json.dumps(data).encode('utf-8'))


def get_user(request):
    """Returns the user from the request cookie, or ``None``."""

    from toxicwebui.ui.config import get_cookie_secret

    payload = decode(request.cookies.get(COOKIE_NAME), get_cookie_secret())
    if payload is None:
        return None

    try:
        data = json.loads(base64.decodebytes(payload).decode('utf-8'))
    except ValueError:
        return None

    return UserInterface(None, data)
