# -*- coding: utf-8 -*-
# The ports the test daemons listen on.
#
# The confs in testdata/ read them from the environment, with the value the
# suite always used as the default. A daemon left over from a previous run
# keeps the port of its conf, so the next run takes a different one and does
# not have to kill anything.

import os
import socket

HOST = '127.0.0.1'

# the port of each service and the variable that carries it. The names are
# the ones the confs already document, so a conf reads its own setting name
DEFAULTS = {'hole': (1111, 'HOLE_PORT'),
            'webhook': (8123, 'WEBHOOK_PORT'),
            'slave': (2222, 'SLAVE_PORT'),
            'poller': (9911, 'POLLER_PORT'),
            'secrets': (9745, 'SECRETS_PORT'),
            'notifications': (8345, 'NOTIFICATIONS_PORT'),
            'ui': (8877, 'UI_WEB_PORT')}

PORTS = {service: port for service, (port, _) in DEFAULTS.items()}
ENV = {service: var for service, (_, var) in DEFAULTS.items()}


def free_port(taken=()):
    """Returns a port nobody is listening on and not in ``taken``.

    The socket is closed before the daemon binds it, so another program can
    take the port in between. That shows up as a daemon that never answers,
    not as a suite that passes for the wrong reason.
    """

    while True:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.bind((HOST, 0))
            port = sock.getsockname()[1]

        if port not in taken:
            return port


def setup():
    """Exports a free port for every service and returns them.

    The confs are read when the settings module is created, so this runs
    before that. Under CI the daemons come from the images and read the conf
    with these variables unset, so the ports stay the defaults there.
    """

    if os.environ.get('TEST_DOCKER_IMAGES'):
        return dict(PORTS)

    taken = set()
    for service in DEFAULTS:
        port = free_port(taken)
        taken.add(port)
        PORTS[service] = port
        os.environ[ENV[service]] = str(port)

    return dict(PORTS)


def describe():
    """Returns the ports in one line, for the start of a suite."""

    return 'test ports: ' + ', '.join(
        '{}={}'.format(service, PORTS[service]) for service in sorted(PORTS))
