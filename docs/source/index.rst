Toxicwebui: A (not so) nice web interface for toxicbuild
========================================================


Install
-------

To install it use pip:

.. code-block:: sh

   $ pip install toxicwebui --extra-index-url=https://pypi.poraodojuca.dev



Setup & config
--------------

Before executing builds you must create an environment for toxicwebui.
To do so use:

.. code-block:: sh

   $ toxicwebui create ~/webui-env

This is going to create a ``~/webui-env`` directory with a ``toxicwebui.conf``
file in it. This file is used to configure toxicwebui.

Check the configuration instructions for details

.. toctree::
   :maxdepth: 1

   config


Run the server
--------------

When the configuration is done you can run the server with:

.. code-block:: sh

   $ toxicwebui start ~/webui-env

The server listens on ``WEBUI_PORT`` (8889 by default). Use ``--host`` and
``--port`` to change it, and ``--daemonize`` to run it in the background.

To run the application without the environment use:

.. code-block:: sh

   $ TOXICWEBUI_SETTINGS=~/.webui-env/toxicui.conf python -m toxicwebui.ui --port 8889

The UI is an ASGI app served by uvicorn. It talks to the master's hole for
the data and to the broker for the stream of build events, so it needs the
same broker the master publishes to.

For all options for the toxicwebui command execute

.. code-block:: sh

   $ toxicwebui --help


What the UI does
----------------

The interface reads the account in the master and shows:

* The list of repositories, with the status of each one updating as the
  buildsets run.

* The waterfall of a repository: one row per buildset and one column per
  builder, with a block for the build and one per step. Each block opens the
  page of the build or of the step.

* The summary of a repository, with the buildsets and the builds of each
  one. Use it to rerun a buildset or to cancel a buildset or a single build.

* The page of a build, with the output of each step following the stream,
  and the page of a step with its whole output.

* The settings of a repository: branches, slaves, envvars, secrets, parallel
  builds, enabled switch and notifications. The notifications come from the
  notifications server, so a plugin added there shows up here.

* The pages to manage the repositories and the slaves of the account, and
  the settings of the interface (language and theme) and of the account
  (password).

All pages require a session. The language is a cookie and the theme lives in
the browser, so both follow the account across pages.



CHANGELOG
---------

.. toctree::
   :maxdepth: 1

   CHANGELOG
