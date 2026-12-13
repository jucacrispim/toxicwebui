describe('repo-name.js', function () {
  'use strict';

  // the add form: the name field carries the hint the script paints, and the
  // form carries the url of the check
  var HTML = [
    '<form method="post" action="/repository/add"',
    '      data-name-url="/repository/name-available">',
    '  <div class="field">',
    '    <label for="repo-name">Name</label>',
    '    <input class="input" type="text" id="repo-name" name="name">',
    '    <span class="field-hint" data-name-hint hidden></span>',
    '  </div>',
    '  <button type="submit">Add repository</button>',
    '</form>',
    '<form method="post" action="/root/tupi/settings">',
    '  <div class="field">',
    '    <input class="input" type="text" id="settings-name" name="name" readonly>',
    '    <span class="field-hint" data-name-hint hidden></span>',
    '  </div>',
    '</form>',
    // the add form without the hint: the state of the name is what the
    // button reads, and it does not depend on the node that shows it
    '<form method="post" action="/repository/add"',
    '      data-name-url="/repository/name-available">',
    '  <div class="field">',
    '    <input class="input" type="text" id="bare-name" name="name">',
    '  </div>',
    '</form>'
  ].join('\n');

  var win;
  var calls;

  function setup(answers) {
    return toxicPage({
      html: HTML,
      scripts: ['ui', 'repo-name'],
      before: function (frameWindow) {
        calls = toxicFetch(frameWindow, answers);
        // the debounce is the only timer of the script, and the spec decides
        // when it fires
        frameWindow.setTimeout = function (fn) { fn(); return 0; };
        frameWindow.clearTimeout = function () {};
      }
    });
  }

  function field(id) {
    return win.document.getElementById(id || 'repo-name');
  }

  function type(value, id) {
    var input = field(id);
    input.value = value;
    input.dispatchEvent(new win.Event('input', { bubbles: true }));
    return input;
  }

  function hint() {
    return field().closest('.field').querySelector('[data-name-hint]');
  }

  afterEach(toxicCleanup);

  it('asks the master for the name the reader typed', async function () {
    win = await setup([toxicJson({ available: true })]);

    type('tupi');
    await toxicFlush();

    expect(calls.length).toBe(1);
    expect(calls[0].url).toBe('/repository/name-available?name=tupi');
    expect(calls[0].options.headers.Accept).toBe('application/json');
  });

  it('encodes the name in the query string', async function () {
    win = await setup([toxicJson({ available: true })]);

    type('fix/symlink tupi');
    await toxicFlush();

    expect(calls[0].url)
      .toBe('/repository/name-available?name=fix%2Fsymlink%20tupi');
  });

  it('paints a check when the name is free', async function () {
    win = await setup([toxicJson({ available: true })]);

    type('tupi');
    await toxicFlush();

    var box = hint();
    expect(box.hidden).toBe(false);
    expect(box.classList.contains('is-ok')).toBe(true);
    expect(box.classList.contains('is-bad')).toBe(false);
    expect(box.textContent.trim()).toBe('Name is available.');
    expect(box.querySelector('use').getAttribute('href')).toContain('#check');
  });

  it('paints an x when the name is taken', async function () {
    win = await setup([toxicJson({ available: false })]);

    type('tupi');
    await toxicFlush();

    var box = hint();
    expect(box.hidden).toBe(false);
    expect(box.classList.contains('is-bad')).toBe(true);
    expect(box.classList.contains('is-ok')).toBe(false);
    expect(box.textContent.trim()).toBe('Name is not available.');
    expect(box.querySelector('use').getAttribute('href')).toContain('#x');
  });

  it('says nothing for an empty name and asks nothing', async function () {
    win = await setup([toxicJson({ available: true })]);

    type('tupi');
    await toxicFlush();
    expect(hint().hidden).toBe(false);

    type('   ');
    await toxicFlush();

    expect(hint().hidden).toBe(true);
    // the first name was asked, the empty one was not
    expect(calls.length).toBe(1);
  });

  it('hides the hint when the check itself fails', async function () {
    // the submit refuses a taken name on its own, so a check that failed
    // says nothing instead of guessing
    win = await setup([{ ok: false, status: 500,
                         json: function () { return Promise.resolve({}); } }]);

    type('tupi');
    await toxicFlush();

    expect(hint().hidden).toBe(true);
    expect(hint().textContent).toBe('');
  });

  it('keeps the answer of the last name typed', async function () {
    // the reader types one letter at a time, and the answer of the name
    // that was replaced is not about the name on the screen
    win = await setup([toxicJson({ available: true }),
                       toxicJson({ available: false })]);

    type('tu');
    type('tupi');
    await toxicFlush();

    expect(hint().classList.contains('is-bad')).toBe(true);
    expect(hint().textContent.trim()).toBe('Name is not available.');
  });

  it('writes the answer on the field', async function () {
    // the button of the add form reads this to stay disabled
    win = await setup([toxicJson({ available: false })]);

    type('tupi');
    await toxicFlush();

    expect(field().dataset.nameState).toBe('bad');
  });

  it('records a free name as free', async function () {
    win = await setup([toxicJson({ available: true })]);

    type('tupi');
    await toxicFlush();

    expect(field().dataset.nameState).toBe('ok');
  });

  it('forgets the answer when the name changes', async function () {
    // the answer is about the name that was replaced, and a taken name that
    // the reader is already editing cannot keep the button disabled
    win = await setup([toxicJson({ available: false })]);

    type('tupi');
    await toxicFlush();
    expect(field().dataset.nameState).toBe('bad');

    var input = field();
    input.value = '';
    input.dispatchEvent(new win.Event('input', { bubbles: true }));

    expect(input.dataset.nameState).toBe('');
  });

  it('writes the state even when the form has no hint', async function () {
    // the button of the add form reads the state, and a form without the
    // node that shows the answer still has to tell the button what it knows
    win = await setup([toxicJson({ available: false })]);

    var input = type('tupi', 'bare-name');
    await toxicFlush();

    expect(input.dataset.nameState).toBe('bad');
    expect(calls.length).toBe(1);
  });

  it('leaves a form without the check alone', async function () {
    // the settings page has the same field, and its name does not change
    win = await setup([toxicJson({ available: true })]);

    type('tupi', 'settings-name');
    await toxicFlush();

    expect(calls.length).toBe(0);
  });
});
