describe('manage.js', function () {
  'use strict';

  // one row is a form of its own: the checkbox rides in the form and the
  // answer carries the state the server kept
  var HTML = [
    '<p class="lead">',
    '  <span data-count-enabled>1</span> enabled',
    '  &middot; <span data-count-disabled>1</span> disabled',
    '</p>',
    '<div class="repo-row" data-repo-card data-name="tupi">',
    '  <form method="post"',
    '        action="/settings/repositories/root/tupi/enabled"',
    '        data-manage-enabled>',
    '    <label class="switch">',
    '      <input type="checkbox" name="enabled" checked>',
    '      <span class="switch-track"></span>',
    '    </label>',
    '  </form>',
    '</div>',
    '<div class="repo-row is-disabled" data-repo-card data-name="llm-bridge">',
    '  <form method="post"',
    '        action="/settings/repositories/root/llm-bridge/enabled"',
    '        data-manage-enabled>',
    '    <label class="switch">',
    '      <input type="checkbox" name="enabled">',
    '      <span class="switch-track"></span>',
    '    </label>',
    '  </form>',
    '</div>'
  ].join('\n');

  var win;
  var calls;

  function setup(answers) {
    return toxicPage({
      html: HTML,
      scripts: ['ui', 'manage'],
      before: function (frameWindow) {
        calls = toxicFetch(frameWindow, answers);
      }
    });
  }

  function row(name) {
    return win.document.querySelector('[data-repo-card][data-name="' + name +
                                      '"]');
  }

  function box(name) {
    return row(name).querySelector('input[name=enabled]');
  }

  function toggle(name, checked) {
    var node = box(name);
    node.checked = checked;
    node.dispatchEvent(new win.Event('change', { bubbles: true }));
  }

  function count(name) {
    return win.document.querySelector('[data-count-' + name + ']').textContent;
  }

  afterEach(toxicCleanup);

  it('posts the checked box and asks for json', async function () {
    win = await setup([toxicJson({ enabled: true })]);

    toggle('llm-bridge', true);
    await toxicWaitFor(function () { return calls.length === 1; });

    expect(calls[0].url).toBe('/settings/repositories/root/llm-bridge/enabled');
    expect(calls[0].options.method).toBe('POST');
    expect(calls[0].options.headers.Accept).toBe('application/json');
    expect(String(calls[0].options.body)).toBe('enabled=on');
  });

  it('sends an empty body when the box goes off', async function () {
    win = await setup([toxicJson({ enabled: false })]);

    toggle('tupi', false);
    await toxicWaitFor(function () { return calls.length === 1; });

    expect(String(calls[0].options.body)).toBe('');
  });

  it('marks the row and repaints the counts', async function () {
    win = await setup([toxicJson({ enabled: false })]);

    toggle('tupi', false);
    await toxicWaitFor(function () {
      return row('tupi').classList.contains('is-disabled');
    });

    expect(count('enabled')).toBe('0');
    expect(count('disabled')).toBe('2');
  });

  it('undoes the marking when the repository comes back on', async function () {
    win = await setup([toxicJson({ enabled: true })]);

    toggle('llm-bridge', true);
    await toxicWaitFor(function () {
      return !row('llm-bridge').classList.contains('is-disabled');
    });

    expect(count('enabled')).toBe('2');
    expect(count('disabled')).toBe('0');
  });

  it('puts the box back and says it failed', async function () {
    win = await setup([{ ok: false, status: 500,
                         json: function () { return Promise.resolve({}); } }]);

    toggle('tupi', false);
    await toxicWaitFor(function () {
      return Boolean(win.document.querySelector('.toast'));
    });

    expect(box('tupi').checked).toBe(true);
    expect(row('tupi').classList.contains('is-disabled')).toBe(false);
    expect(count('enabled')).toBe('1');
    expect(win.document.querySelector('.toast').dataset.status).toBe('fail');
  });

  it('does not touch another checkbox form of the page', async function () {
    win = await setup([toxicJson({ enabled: true })]);

    // the settings page has a checkbox called enabled in a form of its own
    win.document.body.insertAdjacentHTML(
      'beforeend',
      '<form data-remote="general"><input type="checkbox" name="enabled" ' +
      'checked></form>');
    var other = win.document.querySelector('form[data-remote] input');
    other.checked = false;
    other.dispatchEvent(new win.Event('change', { bubbles: true }));

    await toxicFlush();

    expect(calls.length).toBe(0);
  });

  it('sends the user to the login page when the session is gone',
     async function () {
       win = await setup([{ ok: false, status: 401,
                            json: function () { return Promise.resolve({}); } }]);

       var frame = win.__frame;
       toggle('tupi', false);

       await toxicWaitFor(function () {
         var current = frame.contentWindow;
         return Boolean(current) && current.location.pathname === '/login';
       });

       expect(frame.contentWindow.location.pathname).toBe('/login');
     });
});
