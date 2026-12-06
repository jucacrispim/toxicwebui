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

"""Starts the UI: ``python -m toxicwebui.ui --port 8889``.

The port is the one the settings file does not carry, so it stays on the
command line while both UIs run side by side.
"""

import argparse


def parse_args(argv=None):
    """Returns the command line arguments."""

    parser = argparse.ArgumentParser(
        description='Run the toxicbuild web ui')
    parser.add_argument('--host', default='127.0.0.1')
    parser.add_argument('--port', type=int, default=8889)
    parser.add_argument('--reload', action='store_true')
    return parser.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)

    import uvicorn

    if args.reload:
        uvicorn.run('toxicwebui.ui.app:create_app', factory=True,
                    host=args.host, port=args.port, reload=True)
        return

    from toxicwebui.ui.app import create_app

    uvicorn.run(create_app(), host=args.host, port=args.port)


if __name__ == '__main__':
    main()
