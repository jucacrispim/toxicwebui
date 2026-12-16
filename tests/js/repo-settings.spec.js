describe('repo-settings.js', function () {
  'use strict';

  // the head of the settings page carries the base url the script builds the
  // new rows from, and each form carries the kind of answer it expects
  var HTML = [
    '<main data-settings-url="/root/tupi/settings">',
    '  <p class="lead"><span class="mono">old</span><span data-disabled-label hidden> &middot; disabled</span></p>',
    '  <ul class="chips" id="branches-list" data-empty="No branch configuration.">',
    '    <li class="chip" data-branch="main">main',
    '      <form method="post" action="/root/tupi/settings/branches/remove"',
    '            data-remote="branch-remove">',
    '        <input type="hidden" name="branch" value="main">',
    '        <button class="x-btn" type="submit">x</button>',
    '      </form>',
    '    </li>',
    '  </ul>',
    '  <form class="add-row" method="post" id="branch-add"',
    '        action="/root/tupi/settings/branches/add" data-remote="branch-add">',
    '    <input class="input" type="text" name="branch">',
    '    <input type="checkbox" name="notify_only_latest" checked>',
    '    <button type="submit">Add branch</button>',
    '  </form>',
    '  <form class="add-row" method="post" id="parallel"',
    '        action="/root/tupi/settings/parallel-builds" data-remote="parallel">',
    '    <input name="parallel_builds" value="3">',
    '    <button type="submit">Save</button>',
    '  </form>',
    '  <div class="kv-list" id="slaves-list">',
    '    <div class="slave-row" data-slave="staging">',
    '      <span class="slave-name">staging</span>',
    '      <form method="post" action="/root/tupi/settings/slaves/add"',
    '            data-remote="slave-add">',
    '        <input type="hidden" name="slave" value="staging">',
    '        <button class="btn btn-sm" type="submit">Add</button>',
    '      </form>',
    '    </div>',
    '  </div>',
    '  <div class="kv-list" id="envvars-list">',
    '    <form class="kv-row" method="post" action="/root/tupi/settings/envvars/remove"',
    '          data-remote="envvar-remove" data-envvar="GOFLAGS">',
    '      <input class="input key" type="text" name="key" value="GOFLAGS" readonly>',
    '      <input class="input" type="text" value="-mod=vendor" readonly>',
    '      <button class="x-btn" type="submit">x</button>',
    '    </form>',
    '  </div>',
    '  <form class="add-row" method="post" id="envvar-add"',
    '        action="/root/tupi/settings/envvars/add" data-remote="envvar-add">',
    '    <input class="input key" type="text" name="key">',
    '    <input class="input" type="text" name="value">',
    '    <button type="submit">Add</button>',
    '  </form>',
    '  <div class="kv-list" id="secrets-list"></div>',
    '  <form class="add-row" method="post" id="secret-add"',
    '        action="/root/tupi/settings/secrets/add" data-remote="secret-add">',
    '    <input class="input key" type="text" name="key" value="TOKEN">',
    '    <input class="input secret-value" type="password" name="value" value="s3cr3t">',
    '    <button type="submit">Add</button>',
    '  </form>',
    '  <form method="post" id="general"',
    '        action="/root/tupi/settings" data-remote="general">',
    '    <input class="input" type="text" name="url" value="git@example.com:new.git">',
    '    <input type="checkbox" name="enabled" checked>',
    '    <button type="submit">Save changes</button>',
    '  </form>',
    '  <form method="post" id="delete"',
    '        action="/root/tupi/settings/delete" data-remote="delete">',
    '    <button class="btn btn-danger" type="submit">Delete</button>',
    '  </form>',
    '</main>'
  ].join('\n');

  var win;
  var calls;

  function setup(answers, hooks) {
    hooks = hooks || {};

    return toxicPage({
      html: HTML,
      scripts: ['ui', 'repo-settings'],
      before: function (frameWindow) {
        calls = toxicFetch(frameWindow, answers);
        if (hooks.clipboard) {
          toxicClipboard(frameWindow, hooks.clipboard.writeText);
        }
      }
    });
  }

  function send(target) {
    var node = typeof target === 'string'
      ? win.document.getElementById(target)
      : target;
    node.dispatchEvent(new win.Event('submit', { bubbles: true,
                                                 cancelable: true }));
    return node;
  }

  afterEach(toxicCleanup);

  it('sends the form body as urlencoded and asks for json', async function () {
    win = await setup([toxicJson({ branch: { name: 'release',
                                             only_latest: true } })]);

    var form = win.document.getElementById('branch-add');
    form.querySelector('[name=branch]').value = 'release';
    send(form);
    await toxicWaitFor(function () {
      return win.document.querySelector('[data-branch="release"]');
    });

    expect(calls.length).toBe(1);
    expect(calls[0].url).toBe('/root/tupi/settings/branches/add');
    expect(calls[0].options.method).toBe('POST');
    expect(calls[0].options.headers.Accept).toBe('application/json');
    expect(String(calls[0].options.body))
      .toBe('branch=release&notify_only_latest=on');
  });

  it('adds the branch to the list and clears the form', async function () {
    win = await setup([toxicJson({ branch: { name: 'release',
                                             only_latest: false } })]);

    var form = win.document.getElementById('branch-add');
    form.querySelector('[name=branch]').value = 'release';
    form = send(form);
    await toxicWaitFor(function () {
      return win.document.querySelector('[data-branch="release"]');
    });

    var chips = win.document.querySelectorAll('#branches-list [data-branch]');
    expect(chips.length).toBe(2);
    expect(win.document.querySelector('[data-branch="release"]')
      .textContent).toContain('release');
    // the form is empty again, ready for the next branch
    expect(form.querySelector('[name=branch]').value).toBe('');
  });

  it('removes the branch the answer names', async function () {
    win = await setup([toxicJson({ branch: 'main' })]);

    var form = win.document.querySelector(
      '#branches-list [data-branch="main"] form');
    form.dispatchEvent(new win.Event('submit', { bubbles: true,
                                                 cancelable: true }));
    await toxicWaitFor(function () {
      return !win.document.querySelector('[data-branch="main"]');
    });

    // the list is empty, so the placeholder is back
    var empty = win.document.querySelector('[data-empty-node]');
    expect(empty).not.toBeNull();
    expect(empty.textContent).toBe('No branch configuration.');
  });

  it('appends an environment variable, empty value included', async function () {
    win = await setup([toxicJson({ key: 'CGO', value: '' })]);

    var form = win.document.getElementById('envvar-add');
    form.querySelector('[name=key]').value = 'CGO';
    form = send(form);
    await toxicWaitFor(function () {
      return win.document.querySelector('[data-envvar="CGO"]');
    });

    var row = win.document.querySelector('[data-envvar="CGO"]');
    expect(row.querySelector('.input.key').value).toBe('CGO');
    expect(row.action).toContain('/envvars/remove');
    expect(form.querySelector('[name=key]').value).toBe('');
  });

  it('removes the environment variable the answer names', async function () {
    win = await setup([toxicJson({ key: 'GOFLAGS' })]);

    var form = win.document.querySelector('[data-envvar="GOFLAGS"]');
    form.dispatchEvent(new win.Event('submit', { bubbles: true,
                                                 cancelable: true }));
    await toxicWaitFor(function () {
      return !win.document.querySelector('[data-envvar="GOFLAGS"]');
    });

    expect(win.document.querySelectorAll('#envvars-list [data-envvar]').length)
      .toBe(0);
  });

  it('lists a secret by name and never by value', async function () {
    // the value goes in and does not come back: the row is dots
    win = await setup([toxicJson({ key: 'TOKEN' })]);

    send('secret-add');
    await toxicWaitFor(function () {
      return win.document.querySelector('[data-secret="TOKEN"]');
    });

    var row = win.document.querySelector('[data-secret="TOKEN"]');
    expect(row.querySelector('.input.key').value).toBe('TOKEN');
    expect(row.querySelector('.secret-mask')).not.toBeNull();
    expect(row.textContent).not.toContain('s3cr3t');
  });

  it('removes the secret the answer names', async function () {
    win = await setup([toxicJson({ key: 'TOKEN' })]);

    send('secret-add');
    await toxicWaitFor(function () {
      return win.document.querySelector('[data-secret="TOKEN"]');
    });

    var row = win.document.querySelector('[data-secret="TOKEN"]');
    row.dispatchEvent(new win.Event('submit', { bubbles: true,
                                               cancelable: true }));
    await toxicWaitFor(function () {
      return !win.document.querySelector('[data-secret="TOKEN"]');
    });

    expect(win.document.querySelector('[data-secret]')).toBeNull();
  });

  it('turns the slave row into a remove after adding it', async function () {
    win = await setup([toxicJson({ slave: { name: 'staging',
                                            address: '10.0.0.12:7777',
                                            on: true } })]);

    send(win.document.querySelector('.slave-row form'));
    await toxicWaitFor(function () {
      var form = win.document.querySelector('.slave-row form');
      return form.action.indexOf('/slaves/remove') > -1;
    });

    var button = win.document.querySelector('.slave-row button');
    expect(button.textContent.trim()).toBe('Remove');
  });

  it('says the parallel builds were saved', async function () {
    win = await setup([toxicJson({ parallel_builds: 3 })]);

    send('parallel');
    await toxicWaitFor(function () {
      return win.document.querySelector('.toast');
    });

    var toast = win.document.querySelector('.toast');
    expect(toast.textContent).toBe('Saved');
    expect(toast.dataset.status).toBe('success');
  });

  it('says the general settings were saved and repaints the head',
     async function () {
       win = await setup([toxicJson({ url: 'git@example.com:new.git',
                                      enabled: true })]);

       var form = send('general');
       await toxicWaitFor(function () {
         return win.document.querySelector('.toast');
       });

       expect(win.document.querySelector('.toast').textContent).toBe('Saved');
       expect(win.document.querySelector('.lead .mono').textContent)
         .toBe('git@example.com:new.git');
       expect(String(calls[0].options.body))
         .toBe('url=git%40example.com%3Anew.git&enabled=on');
       expect(form).not.toBeNull();
     });

  it('leaves for the list after deleting the repository', async function () {
    win = await setup([toxicJson({ url: '/' })]);

    var frame = win.__frame;
    send('delete');

    await toxicWaitFor(function () {
      return frame.contentWindow.location.pathname === '/';
    });

    expect(frame.contentWindow.location.pathname).toBe('/');
  });

  it('says why the row failed and leaves the form alone', async function () {
    win = await setup([toxicJson({ error: 'The branch needs a name.' }, 400)]);

    var form = win.document.getElementById('branch-add');
    form.querySelector('[name=branch]').value = 'release';
    form = send(form);
    await toxicWaitFor(function () {
      return win.document.querySelector('.toast');
    });

    var toast = win.document.querySelector('.toast');
    expect(toast.textContent).toBe('The branch needs a name.');
    expect(toast.dataset.status).toBe('fail');
    expect(win.document.querySelector('[data-branch="release"]')).toBeNull();
    expect(form.querySelector('[name=branch]').value).toBe('release');
  });

  it('sends the user to the login page when the session is gone',
     async function () {
       win = await setup([{ ok: false, status: 401,
                            json: function () { return Promise.resolve({}); } }]);

       var frame = win.__frame;
       send('general');

       await toxicWaitFor(function () {
         var current = frame.contentWindow;
         return Boolean(current) && current.location.pathname === '/login';
       });

       expect(frame.contentWindow.location.pathname).toBe('/login');
     });

  it('says it could not save when the request fails', async function () {
    win = await setup([{ ok: false, status: 500,
                         json: function () { return Promise.resolve({}); } }]);

    send('general');
    await toxicWaitFor(function () {
      return win.document.querySelector('.toast');
    });

    var toast = win.document.querySelector('.toast');
    expect(toast.textContent).toBe('Could not save');
    expect(toast.dataset.status).toBe('fail');
  });

  it('leaves a form of another page to the script of that page',
     async function () {
       // the notifications page has forms with the same data-remote, and the
       // two scripts listen on the document
       win = await setup([toxicJson({})]);
       win.document.body.insertAdjacentHTML(
         'beforeend',
         '<main data-notifications-url="/x">' +
           '<form data-remote="notification-save" action="/x/save">' +
             '<input name="a" value="1">' +
             '<button type="submit">Save</button>' +
           '</form>' +
         '</main>');

       var node = win.document.querySelector('[data-notifications-url] form');
       node.dispatchEvent(new win.Event('submit', { bubbles: true,
                                                    cancelable: true }));
       await toxicFlush();

       expect(calls.length).toBe(0);
     });

  describe('the enabled switch', function () {
    // a checkbox in a form fires change and not submit: a click on it is
    // not a click on a button, and nothing would leave the page
    function flip(checked) {
      var box = win.document.querySelector('#general [name=enabled]');
      box.checked = checked;
      box.dispatchEvent(new win.Event('change', { bubbles: true }));
      return box;
    }

    it('saves the state alone, without the url of the form', async function () {
      win = await setup([toxicJson({ enabled: false })]);

      flip(false);
      await toxicWaitFor(function () { return calls.length === 1; });

      expect(calls[0].url).toBe('/root/tupi/settings/enabled');
      expect(calls[0].options.method).toBe('POST');
      expect(String(calls[0].options.body)).toBe('');
    });

    it('sends the state when it is turned on', async function () {
      win = await setup([toxicJson({ enabled: true })]);

      flip(true);
      await toxicWaitFor(function () { return calls.length === 1; });

      expect(String(calls[0].options.body)).toBe('enabled=on');
    });

    it('shows the label of the head when it goes off', async function () {
      win = await setup([toxicJson({ enabled: false })]);

      var label = win.document.querySelector('[data-disabled-label]');
      expect(label.hidden).toBe(true);

      flip(false);
      await toxicWaitFor(function () { return !label.hidden; });

      expect(label.hidden).toBe(false);
    });

    it('hides the label of the head when it goes back on', async function () {
      win = await setup([toxicJson({ enabled: true })]);

      var label = win.document.querySelector('[data-disabled-label]');
      label.hidden = false;

      flip(true);
      await toxicWaitFor(function () { return label.hidden; });

      expect(label.hidden).toBe(true);
    });

    it('puts the box back when the save fails', async function () {
      // otherwise the page says one thing and the repository another
      win = await setup([toxicJson({ error: 'Nope.' }, 400)]);

      var box = flip(false);
      await toxicWaitFor(function () {
        return win.document.querySelector('.toast');
      });

      expect(box.checked).toBe(true);
      expect(win.document.querySelector('.toast').textContent).toBe('Nope.');
    });
  });
});

describe('repo-settings.js the secrets of the advanced card', function () {
  'use strict';

  // the card starts closed, and the list of secrets comes from a service of
  // its own: it is fetched when the card opens and not with the page
  var CLOSED = [
    '<main data-settings-url="/root/tupi/settings">',
    '  <details class="card advanced-card">',
    '    <div class="kv-list" id="secrets-list"',
    '         data-secrets-url="/root/tupi/settings/secrets"></div>',
    '    <form class="add-row" method="post" id="secret-add"',
    '          action="/root/tupi/settings/secrets/add"',
    '          data-remote="secret-add">',
    '      <input name="key" value="NEW">',
    '      <input name="value" value="s3cr3t">',
    '      <button type="submit">Add</button>',
    '    </form>',
    '  </details>',
    '</main>'
  ].join('\n');

  // the card that came open from the server, which is the case of an error
  var OPEN = CLOSED.replace('<details class="card advanced-card">',
                            '<details class="card advanced-card" open>');

  var win;
  var calls;

  function setup(answers, html) {
    return toxicPage({
      html: html || CLOSED,
      scripts: ['ui', 'repo-settings'],
      before: function (frameWindow) {
        calls = toxicFetch(frameWindow, answers);
      }
    });
  }

  function list() {
    return win.document.getElementById('secrets-list');
  }

  function open() {
    // the browser queues the toggle of an open change by itself, and that is
    // the event the script listens to. A synthetic dispatch here would run
    // the listener twice
    var card = win.document.querySelector('details');
    card.open = true;
    return card;
  }

  afterEach(toxicCleanup);

  it('does not ask for the secrets while the card is closed',
     async function () {
       win = await setup([toxicJson({ secrets: [] })]);

       await toxicFlush();

       expect(calls.length).toBe(0);
     });

  it('asks for the secrets when the card opens', async function () {
    win = await setup([toxicJson({ secrets: [{ key: 'TOKEN' }] })]);

    open();
    await toxicWaitFor(function () {
      return win.document.querySelector('[data-secret="TOKEN"]');
    });

    expect(calls.length).toBe(1);
    expect(calls[0].url).toBe('/root/tupi/settings/secrets');
    expect(calls[0].options.headers.Accept).toBe('application/json');
    var row = win.document.querySelector('[data-secret="TOKEN"]');
    // the value never comes back from the server: the row is dots
    expect(row.querySelector('.secret-mask')).not.toBeNull();
  });

  it('does not ask again when the card is closed and opened', async function () {
    win = await setup([toxicJson({ secrets: [{ key: 'TOKEN' }] })]);

    var card = open();
    await toxicWaitFor(function () {
      return win.document.querySelector('[data-secret="TOKEN"]');
    });

    card.open = false;
    open();
    await toxicFlush();

    expect(calls.length).toBe(1);
  });

  it('asks on load when the card comes open from the server',
     async function () {
       win = await setup([toxicJson({ secrets: [{ key: 'TOKEN' }] })], OPEN);

       await toxicWaitFor(function () {
         return win.document.querySelector('[data-secret="TOKEN"]');
       });

       expect(calls.length).toBe(1);
     });

  it('does not repeat a secret added during the visit', async function () {
    // one answer per call: the first is the post of the form, the second is
    // the list the card asks for when it opens
    win = await setup([toxicJson({ key: 'NEW' }),
                       toxicJson({ secrets: [{ key: 'NEW' }] })]);

    // the form posts the same url the page lists, and the row is already
    // in the list when the answer of the list arrives
    var form = win.document.getElementById('secret-add');
    form.dispatchEvent(new win.Event('submit', { bubbles: true,
                                                 cancelable: true }));
    await toxicWaitFor(function () {
      return win.document.querySelector('[data-secret="NEW"]');
    });

    open();
    await toxicWaitFor(function () { return calls.length === 2; });
    await toxicFlush();

    expect(list().querySelectorAll('[data-secret="NEW"]').length).toBe(1);
  });

  it('tries the list again on the next open when the fetch fails',
     async function () {
       win = await setup([
         { ok: false, status: 500,
           json: function () { return Promise.resolve({}); } },
         toxicJson({ secrets: [{ key: 'TOKEN' }] })
       ]);

       var card = open();
       await toxicWaitFor(function () { return calls.length === 1; });
       await toxicFlush();

       expect(win.document.querySelector('[data-secret]')).toBeNull();

       card.open = false;
       open();
       await toxicWaitFor(function () {
         return win.document.querySelector('[data-secret="TOKEN"]');
       });

       expect(calls.length).toBe(2);
     });

  it('sends the user to the login page when the session is gone',
     async function () {
       win = await setup([{ ok: false, status: 401,
                            json: function () { return Promise.resolve({}); } }]);

       var frame = win.__frame;
       open();

       await toxicWaitFor(function () {
         var current = frame.contentWindow;
         return Boolean(current) && current.location.pathname === '/login';
       });

       expect(frame.contentWindow.location.pathname).toBe('/login');
     });
});
