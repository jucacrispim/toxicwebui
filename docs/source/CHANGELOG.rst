Changelog
=========

* v0.13.0

  - The web ui consumes the stream queues from the broker instead of
    keeping a hole connection open. The master answers a stream request
    with the names of the queues and closes.
  - The ``event_types`` filter moved here: the queue carries every event of
    the repositories of the account.
  - The ``build-info`` and ``step-info`` streams request the step output as
    ``step_output_info``, the name the master publishes. They asked for
    ``step_output_arrived``, the name of the master's signal, which the
    filter here never saw.
  - ``RABBITMQ_CONNECTION`` in ``toxicui.conf``. It reads ``AMQPHOST``,
    ``AMQPPORT``, ``AMQPLOGIN``, ``AMQPVIRTUALHOST`` and ``AMQPASSWORD``.
  - The stream reconnects after the broker closes the connection. The webui
    asks the master for a new queue, so a queue that expired with nobody
    reading it is replaced.
  - ``repo_added`` is an account level event, like ``repo_status_changed``.
  - ``StreamConnector.plug()`` returns the instance, so a caller can tell if
    the queues are bound before it acts on a repository.
  - The consumers are cancelled when the browser closes. A consumer blocked
    in ``fetch_message`` only leaves when a message arrives, so without this
    it kept a channel of a repository nobody was watching.
  - Functional tests of the stream in ``tests/functional/test_stream.py``.
  - Requires ``toxiccommon==0.14.0``.

* v0.12.0

  - Bind the ToxicBuild user id to the oauth ``state`` in the import urls
    (``_get_import_url`` helper), so the integrations service can identify
    the user without relying on the session cookie.
  - GitHub: also send the signed ``state`` in the import url
    (``_get_github_import_url``).
  - Requires ``toxiccore>=0.14.0`` (``create_validation_string`` now
    supports carrying data).

* v0.11.1

  - Fix ``create`` to read the config template from the ``toxicwebui``
    package instead of ``toxicmaster``

* v0.11.0

  - Migrated `toxicwebui` from HTTP transport to TCP for notifications using
    `toxiccore`'s `BaseToxicClient`.

* V0.10.1

  - Fix packaging

* v0.10.0

  - First version on its own repo outside toxicuild
