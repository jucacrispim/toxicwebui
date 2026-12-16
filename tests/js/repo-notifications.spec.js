describe('repo-notifications.js', function () {
  'use strict';

  // two cards: one on and one off. The script paints the summary with the
  // answer, so the fixture carries both pills and both buttons
  var HTML = [
    '<main data-notifications-url="/root/tupi/notifications">',
    '  <details class="notif is-on" open>',
    '    <summary>',
    '      <span class="notif-sub">2 branches &middot; 1 status</span>',
    '      <span data-notif-on><span class="pill">enabled</span></span>',
    '      <span data-notif-off hidden><span class="pill pill-plain">disabled</span></span>',
    '    </summary>',
    '    <form method="post"',
    '          action="/root/tupi/notifications/slack-notification"',
    '          data-remote="notification-save">',
    '      <input name="webhook_url" value="https://x">',
    '      <button class="btn btn-primary" type="submit">',
    '        <span data-notif-label>Save changes</span>',
    '      </button>',
    '      <button class="btn btn-danger" type="submit"',
    '              data-remote="notification-disable" data-notif-disable',
    '              formaction="/root/tupi/notifications/slack-notification/disable">',
    '        Disable',
    '      </button>',
    '    </form>',
    '  </details>',
    '  <details class="notif is-off">',
    '    <summary>',
    '      <span class="notif-sub">not configured</span>',
    '      <span data-notif-on hidden><span class="pill">enabled</span></span>',
    '      <span data-notif-off><span class="pill pill-plain">disabled</span></span>',
    '    </summary>',
    '    <form method="post"',
    '          action="/root/tupi/notifications/custom-webhook"',
    '          data-remote="notification-save">',
    '      <input name="webhook_url" value="">',
    '      <button class="btn btn-primary" type="submit">',
    '        <span data-notif-label>Enable</span>',
    '      </button>',
    '      <button class="btn btn-danger" type="submit"',
    '              data-remote="notification-disable" data-notif-disable',
    '              formaction="/root/tupi/notifications/custom-webhook/disable"',
    '              hidden>Disable</button>',
    '    </form>',
    '  </details>',
    '</main>'
  ].join('\n');

  var win;
  var calls;

  function setup(answers) {
    return toxicPage({
      html: HTML,
      scripts: ['ui', 'repo-notifications'],
      before: function (frameWindow) {
        calls = toxicFetch(frameWindow, answers);
      }
    });
  }

  function card(index) {
    return win.document.querySelectorAll('.notif')[index || 0];
  }

  function send(node) {
    node.dispatchEvent(new win.Event('submit', { bubbles: true,
                                                 cancelable: true }));
    return node;
  }

  afterEach(toxicCleanup);

  it('sends the form body as urlencoded and asks for json', async function () {
    win = await setup([toxicJson({ enabled: true, sub: 'every branch',
                                   label: 'Save changes' })]);

    var form = card(1).querySelector('form');
    form.querySelector('[name=webhook_url]').value = 'https://y';
    send(form);
    await toxicWaitFor(function () { return calls.length === 1; });

    expect(calls[0].url).toBe('/root/tupi/notifications/custom-webhook');
    expect(calls[0].options.method).toBe('POST');
    expect(calls[0].options.headers.Accept).toBe('application/json');
    expect(String(calls[0].options.body)).toBe('webhook_url=https%3A%2F%2Fy');
  });

  it('turns a disabled card on with the answer', async function () {
    win = await setup([toxicJson({ enabled: true,
                                   sub: 'every branch \u00b7 every status',
                                   label: 'Save changes' })]);

    var node = card(1);
    send(node.querySelector('form'));
    await toxicWaitFor(function () { return node.classList.contains('is-on'); });

    expect(node.querySelector('[data-notif-on]').hidden).toBe(false);
    expect(node.querySelector('[data-notif-off]').hidden).toBe(true);
    expect(node.querySelector('[data-notif-disable]').hidden).toBe(false);
    expect(node.querySelector('[data-notif-label]').textContent)
      .toBe('Save changes');
    expect(node.querySelector('.notif-sub').textContent)
      .toBe('every branch \u00b7 every status');
  });

  it('posts the disable to the url of the button', async function () {
    win = await setup([toxicJson({ enabled: false, sub: 'not configured',
                                   label: 'Enable' })]);

    var node = card(0);
    node.querySelector('[data-notif-disable]').click();
    await toxicWaitFor(function () { return calls.length === 1; });

    expect(calls[0].url)
      .toBe('/root/tupi/notifications/slack-notification/disable');
    // the button says the kind of the answer, so the card goes off
    await toxicWaitFor(function () { return !node.classList.contains('is-on'); });
    expect(node.querySelector('[data-notif-on]').hidden).toBe(true);
    expect(node.querySelector('[data-notif-disable]').hidden).toBe(true);
    expect(node.querySelector('[data-notif-label]').textContent).toBe('Enable');
  });

  it('says a save that changed nothing was saved', async function () {
    // the pill is already the answer of a save that changed something, so
    // the toast is only for the one that did not
    win = await setup([toxicJson({ enabled: true, sub: 'every branch',
                                   label: 'Save changes' })]);

    send(card(0).querySelector('form'));
    await toxicWaitFor(function () {
      return win.document.querySelector('.toast');
    });

    var toast = win.document.querySelector('.toast');
    expect(toast.textContent).toBe('Saved');
    expect(toast.dataset.status).toBe('success');
  });

  it('says why the save failed and leaves the card alone', async function () {
    win = await setup([toxicJson({ error: 'Webhook URL is required.' }, 400)]);

    var node = card(1);
    send(node.querySelector('form'));
    await toxicWaitFor(function () {
      return win.document.querySelector('.toast');
    });

    var toast = win.document.querySelector('.toast');
    expect(toast.textContent).toBe('Webhook URL is required.');
    expect(toast.dataset.status).toBe('fail');
    expect(node.classList.contains('is-on')).toBe(false);
  });

  it('says it could not save when the request fails', async function () {
    win = await setup([{ ok: false, status: 500,
                         json: function () { return Promise.resolve({}); } }]);

    send(card(1).querySelector('form'));
    await toxicWaitFor(function () {
      return win.document.querySelector('.toast');
    });

    expect(win.document.querySelector('.toast').textContent)
      .toBe('Could not save');
  });

  it('sends the user to the login page when the session is gone',
     async function () {
       win = await setup([{ ok: false, status: 401,
                            json: function () { return Promise.resolve({}); } }]);

       var frame = win.__frame;
       send(card(1).querySelector('form'));

       await toxicWaitFor(function () {
         var current = frame.contentWindow;
         return Boolean(current) && current.location.pathname === '/login';
       });

       expect(frame.contentWindow.location.pathname).toBe('/login');
     });
});

describe('repo-notifications.js save button', function () {
  'use strict';

  // the disable button comes before the save one and is a submit too, which
  // is why the script looks the save up by its marker and not by the type
  var HTML = [
    '<main data-notifications-url="/root/tupi/notifications">',
    '  <details class="notif is-off">',
    '    <form method="post"',
    '          action="/root/tupi/notifications/custom-webhook"',
    '          data-remote="notification-save">',
    '      <input name="webhook_url" required value="">',
    '      <input name="terms" type="checkbox" required>',
    '      <button class="btn btn-danger" type="submit" data-notif-disable',
    '              formaction="/root/tupi/notifications/custom-webhook/disable"',
    '              hidden>Disable</button>',
    '      <button class="btn btn-primary" type="submit" data-notif-save',
    '              disabled>',
    '        <span data-notif-label>Enable</span>',
    '      </button>',
    '    </form>',
    '  </details>',
    '</main>'
  ].join('\n');

  // a form the browser put back together after a reload: the values are
  // there and no input event ever fired
  var FILLED = [
    '<main data-notifications-url="/root/tupi/notifications">',
    '  <details class="notif is-off">',
    '    <form method="post"',
    '          action="/root/tupi/notifications/custom-webhook"',
    '          data-remote="notification-save">',
    '      <input name="webhook_url" required value="https://y">',
    '      <input name="terms" type="checkbox" required checked>',
    '      <button class="btn btn-primary" type="submit" data-notif-save',
    '              disabled>Enable</button>',
    '    </form>',
    '  </details>',
    '</main>'
  ].join('\n');

  var win;

  function setup(html) {
    return toxicPage({
      html: html || HTML,
      scripts: ['ui', 'repo-notifications'],
      before: function (frameWindow) {
        toxicFetch(frameWindow, [toxicJson({})]);
      }
    });
  }

  function form() {
    return win.document.querySelector('form[data-remote]');
  }

  function save() {
    return win.document.querySelector('[data-notif-save]');
  }

  function type(name, value) {
    var input = form().querySelector('[name="' + name + '"]');
    input.value = value;
    input.dispatchEvent(new win.Event('input', { bubbles: true }));
    return input;
  }

  function tick(name) {
    var box = form().querySelector('[name="' + name + '"]');
    box.checked = !box.checked;
    box.dispatchEvent(new win.Event('change', { bubbles: true }));
    return box;
  }

  afterEach(toxicCleanup);

  it('starts disabled and releases the button with every required',
     async function () {
       win = await setup();

       expect(save().disabled).toBe(true);

       type('webhook_url', 'https://y');
       // the checkbox is required too, and one field is not the form
       expect(save().disabled).toBe(true);

       tick('terms');
       expect(save().disabled).toBe(false);
     });

  it('goes back to disabled when a required is erased', async function () {
    win = await setup();

    type('webhook_url', 'https://y');
    tick('terms');
    expect(save().disabled).toBe(false);

    type('webhook_url', '');
    expect(save().disabled).toBe(true);
  });

  it('does not take a field of spaces as filled', async function () {
    win = await setup();

    tick('terms');
    type('webhook_url', '   ');

    expect(save().disabled).toBe(true);
  });

  it('releases the button of a form the browser filled on reload',
     async function () {
       // no input event ever fires for the values the browser put back, so
       // the script settles the button when it loads
       win = await setup(FILLED);

       expect(save().disabled).toBe(false);
     });

  it('leaves the disable button alone', async function () {
    // the disable depends on no field, so emptying the form does not take it
    win = await setup();
    win.document.querySelector('[data-notif-disable]').hidden = false;

    type('webhook_url', '');
    tick('terms');

    expect(win.document.querySelector('[data-notif-disable]').disabled)
      .toBe(false);
  });
});
