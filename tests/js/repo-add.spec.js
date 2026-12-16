describe('repo-add.js', function () {
  'use strict';

  // the add form, with the button the script is about. The fields come
  // empty and the button comes disabled from the server, which is what a
  // browser without the script would show
  var HTML = [
    '<form method="post" action="/repository/add" data-add-form',
    '      data-name-url="/repository/name-available">',
    '  <input class="input" type="text" name="name">',
    '  <span class="field-hint" data-name-hint hidden></span>',
    '  <input class="input" type="text" name="url">',
    '  <button class="btn btn-primary" type="submit" disabled>Add</button>',
    '</form>',
    '<form method="post" action="/root/tupi/settings" data-remote="general">',
    '  <input class="input" type="text" name="name" readonly>',
    '  <input class="input" type="text" name="url">',
    '  <button class="btn btn-primary" type="submit">Save changes</button>',
    '</form>'
  ].join('\n');

  // a form the browser put back together after a reload: the values are
  // there and no input event ever fired
  var FILLED = [
    '<form method="post" action="/repository/add" data-add-form',
    '      data-name-url="/repository/name-available">',
    '  <input class="input" type="text" name="name" value="tupi">',
    '  <input class="input" type="text" name="url" value="git@x:y.git">',
    '  <button class="btn btn-primary" type="submit" disabled>Add</button>',
    '</form>'
  ].join('\n');

  var win;
  var calls;

  function setup(answers, options) {
    options = options || {};

    return toxicPage({
      html: options.html || HTML,
      scripts: options.scripts || ['ui', 'repo-add'],
      before: function (frameWindow) {
        calls = toxicFetch(frameWindow, answers || [toxicJson({})]);
        // the debounce of repo-name.js is the only timer here, and the spec
        // decides when it fires
        frameWindow.setTimeout = function (fn) { fn(); return 0; };
        frameWindow.clearTimeout = function () {};
      }
    });
  }

  function formAt(index) {
    return win.document.querySelectorAll('form')[index || 0];
  }

  function buttonAt(index) {
    return formAt(index).querySelector('button[type=submit]');
  }

  function type(name, value, index) {
    var input = formAt(index).querySelector('[name="' + name + '"]');
    input.value = value;
    input.dispatchEvent(new win.Event('input', { bubbles: true }));
    return input;
  }

  afterEach(toxicCleanup);

  it('starts disabled and releases the button with both fields', async function () {
    win = await setup();

    expect(buttonAt().disabled).toBe(true);

    type('name', 'tupi');
    // one field is not the form
    expect(buttonAt().disabled).toBe(true);

    type('url', 'git@example.com:tupi.git');
    expect(buttonAt().disabled).toBe(false);
  });

  it('goes back to disabled when a required field is erased', async function () {
    win = await setup();

    type('name', 'tupi');
    type('url', 'git@example.com:tupi.git');
    expect(buttonAt().disabled).toBe(false);

    type('url', '');
    expect(buttonAt().disabled).toBe(true);
  });

  it('does not take a field of spaces as filled', async function () {
    win = await setup();

    type('name', 'tupi');
    type('url', '   ');

    expect(buttonAt().disabled).toBe(true);
  });

  it('keeps the button disabled while the name is taken', async function () {
    // the check says the master will refuse the name, so the reader does
    // not get to post it
    win = await setup([toxicJson({ available: false })],
                      { scripts: ['ui', 'repo-name', 'repo-add'] });

    type('name', 'tupi');
    await toxicFlush();
    type('url', 'git@example.com:tupi.git');

    expect(buttonAt().disabled).toBe(true);
  });

  it('releases the button when the name is free', async function () {
    win = await setup([toxicJson({ available: true })],
                      { scripts: ['ui', 'repo-name', 'repo-add'] });

    type('name', 'tupi');
    await toxicFlush();
    type('url', 'git@example.com:tupi.git');

    expect(buttonAt().disabled).toBe(false);
  });

  it('releases the button of a form the browser filled on reload',
     async function () {
       // no input event ever fires for the values the browser put back, so
       // the script settles the button when it loads
       win = await setup(null, { html: FILLED });

       expect(buttonAt().disabled).toBe(false);
     });

  it('reads the fields the form lists as required', async function () {
    // the add form of a slave has other fields and no url at all
    var SLAVE = [
      '<form method="post" action="/slave/add" data-add-form',
      '      data-required="name port token"',
      '      data-name-url="/slave/name-available">',
      '  <input class="input" type="text" name="name">',
      '  <input class="input" type="number" name="port">',
      '  <input class="input" type="text" name="token">',
      '  <button class="btn btn-primary" type="submit" disabled>Add</button>',
      '</form>'
    ].join('\n');
    win = await setup(null, { html: SLAVE });

    type('name', 'local');
    type('port', '7777');
    expect(buttonAt().disabled).toBe(true);

    type('token', '8f2c1a90');
    expect(buttonAt().disabled).toBe(false);
  });

  it('leaves the form of the settings alone', async function () {
    // the page of a repository that exists has nothing to fill
    win = await setup();

    type('name', '', 1);
    type('url', '', 1);

    expect(buttonAt(1).disabled).toBe(false);
  });
});
