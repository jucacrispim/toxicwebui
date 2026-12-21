Changelog
=========

* v0.14.0

  - The web ui was rewritten. Tornado and pyrocumulus are gone. The pages
    are Jinja templates rendered by a FastAPI app served by uvicorn, and
    the scripts live in ``toxicwebui/ui/static/js`` with no bundler.
  - The session cookie is read and written in the signed format of the
    Tornado UI (``2|...``), so a login made in either UI is valid in the
    other while the rewrite runs.
  - The stream of a page is a websocket. The UI consumes the queues the
    broker already has and forwards the events it subscribed to. A socket
    that closes retries with a backoff, and reloads the page once the new
    connection opens, because the events of the gap are gone.
  - New pages: the waterfall with the blocks of each build and step, the
    summary of a repository, the page of a build with the output of each
    step, the page of one step, the settings of a repository (branches,
    slaves, envvars, secrets, parallel builds, enabled switch and
    notifications), the management of repositories and slaves, the
    settings of the interface and of the user, and a page of the
    notifications of a repository.
  - A step is opened from its block in the waterfall. Its page shows the
    output of that step and follows the stream of its build.
  - Cancel a buildset from the waterfall and the summary, and cancel a
    single build from its page, the waterfall and the summary. The master
    has no cancel for a buildset, so the UI cancels each build of it that
    is pending or running.
  - Rerun a buildset or one builder of it. A rerun asked from the page of a
    build opens the page of the build it created.
  - The routes of the settings and of the notifications answer JSON when
    the caller sends ``Accept: application/json`` and a 303 to a form
    without javascript, so the same page works with and without scripts.
  - ``/locale/{code}`` requires a session. The language is stored in a
    cookie and read on every request.
  - ``WEBUI_PORT`` in the conf, with 8889 as default. ``TORNADO_PORT`` is
    still read as a fallback for the confs that came before the rewrite.
  - ``toxicwebui start`` writes the pidfile only with ``--daemonize``.
  - Event bodies of a running build carry the status the build still had
    when it was cancelled, so the UI ignores ``build_cancelled`` until the
    status is ``cancelled``.
  - Requires ``toxiccore==0.14.0`` and ``toxiccommon==0.14.0``.
  - New dependencies: ``asyncblink``, ``jinja2``, ``fastapi``,
    ``uvicorn`` and ``websockets``.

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
