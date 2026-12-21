Toxicwebui config
=================

The configuration of toxicwebui is done using the a configuration file. The configuration
file can be passed using the  ``-c`` flag to the ``toxicwebui`` command
or settings the environment variable ``TOXICWEBUI_SETTINGS``.

This file is a python file, so do what ever you want with it.

Config values
-------------

.. note::

   Although the config is done using a config file, the default
   configuration file created by ``toxicwebui create`` can use
   environment variables instead.


* ``WEBUI_PORT`` - The port for the server to listen. Defaults to `8889`.
  The ``--port`` flag wins over this value.
  Environment variable: ``WEBUI_PORT``

* ``HOLE_HOST`` - Toxicmaster hole server
  Environment variable: ``HOLE_HOST``

* ``HOLE_PORT`` - Toxicmaster hole port
  Environment variable: ``HOLE_PORT``

* ``HOLE_TOKEN`` - Access token for the master.
  Environment variable: ``HOLE_TOKEN``

* ``MASTER_USES_SSL`` - Indicates if the master uses ssl connection
  Environment variable: ``MASTER_USES_SSL``

* ``VALIDATE_CERT_MASTER`` - Validate the master ssl certificate?
  Environment variable: ``VALIDATE_CERT_MASTER``

* ``RABBITMQ_CONNECTION`` - Settings of the broker connection, passed to
  ``asyncamqp.connect()``. The webui consumes the ui stream from the broker,
  so it needs the same broker the master publishes to.
  Environment variables: ``AMQPHOST``, ``AMQPPORT``, ``AMQPLOGIN``,
  ``AMQPVIRTUALHOST``, ``AMQPASSWORD``

* ``TORNADO_OPTS`` - A dict with ``cookie_secret``, the secret that signs
  the session cookie. ``toxicwebui create`` generates one for you.
  Environment variable: ``COOKIE_SECRET``

* ``NOTIFICATIONS_API_URL`` - Base url of the notifications server.
  Environment variable: ``NOTIFICATIONS_API_URL``

* ``NOTIFICATIONS_API_TOKEN`` - Access token of the notifications server.
  Environment variable: ``NOTIFICATIONS_API_TOKEN``

* ``TEMPLATE_DIRS`` and ``STATIC_DIRS`` - Lists of directories for a theme.
  A theme directory goes first in both lists. The webui appends the package
  directories at the end, so a theme can ship only the files it changes.

* ``STATIC_URL`` - Url prefix of the static files. Defaults to ``/static/``.
