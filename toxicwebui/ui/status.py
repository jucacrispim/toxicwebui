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

"""Master statuses, translated to what the stylesheet knows.

The names on the left come from toxicmaster: a buildset, a build step and a
repository all use their own set, and a template should not carry the union
of them. ``style.css`` has one ``[data-status]`` rule per name in
``CSS_STATUSES``, and the pill, the card border and the waterfall square all
read the colour from there.
"""

# the statuses the stylesheet has colours for
CSS_STATUSES = ('success', 'fail', 'warning', 'exception', 'cancelled',
                'running', 'pending')

# statuses that have nothing to report yet, so the card shows a plain pill
PLAIN = ('ready', 'no builds')

# the statuses Build.cancel accepts in the master: anything else raises
# ImpossibleCancellation there, and the hole still answers ok
CANCELLABLE = ('pending', 'running')

# master status -> (css status, sprite icon, label)
STATUS_MAP = {
    'success': ('success', 'check', 'passing'),
    'fail': ('fail', 'x', 'failing'),
    'exception': ('exception', 'alert', 'exception'),
    'warning': ('warning', 'alert', 'warning'),
    # a cancelled build is grey, not an exception: somebody stopped it, and
    # that is not an error of the build
    'cancelled': ('cancelled', 'x', 'cancelled'),
    'running': ('running', 'dot', 'running'),
    'preparing': ('running', 'dot', 'preparing'),
    'pending': ('pending', 'dot', 'pending'),
    'cloning': ('running', 'dot', 'cloning'),
    'clone-exception': ('fail', 'alert', 'clone failed'),
    'no config': ('pending', 'alert', 'no config'),
    'no builds': ('pending', 'dot', 'no builds'),
    'ready': ('pending', 'dot', 'no builds'),
}


def get_status(status):
    """Returns ``(css_status, icon, label, plain)`` for a master status."""

    css_status, icon, label = STATUS_MAP.get(
        status, ('pending', 'dot', status or 'unknown'))
    return css_status, icon, label, status in PLAIN
