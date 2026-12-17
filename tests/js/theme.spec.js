describe('theme.js', function () {
  'use strict';

  var HTML = [
    '<button data-theme-toggle aria-label="Switch theme">',
    '  <svg class="icon"><use href="/static/sprite.svg#moon"></use></svg>',
    '</button>',
    '<label><input type="checkbox" data-theme-switch> dark</label>'
  ].join('\n');

  var win;

  function button() {
    return win.document.querySelector('[data-theme-toggle]');
  }

  function symbol() {
    return button().querySelector('use').getAttribute('href').split('#')[1];
  }

  async function page(prefersDark) {
    return toxicPage({
      html: HTML,
      scripts: ['ui', 'theme'],
      before: function (frameWindow) {
        frameWindow.matchMedia = function () {
          return { matches: Boolean(prefersDark) };
        };
        // the transition is async and would hide the change from the spec
        Object.defineProperty(frameWindow.document, 'startViewTransition', {
          value: undefined
        });
      }
    });
  }

  afterEach(toxicCleanup);

  it('starts from the system preference', async function () {
    win = await page(true);

    expect(button().getAttribute('aria-label')).toBe('Switch to light theme');
    // the icon of the button follows the theme
    expect(symbol()).toBe('sun');
    // the attribute is on the root even though the choice was the system's
    expect(win.document.documentElement.dataset.theme).toBe('dark');
  });

  it('toggles to dark and remembers it', async function () {
    win = await page(false);

    button().click();

    expect(win.document.documentElement.dataset.theme).toBe('dark');
    expect(win.localStorage.getItem('toxic-theme')).toBe('dark');
  });

  it('toggles back to light', async function () {
    win = await page(false);

    button().click();
    button().click();

    expect(win.document.documentElement.dataset.theme).toBe('light');
    expect(win.localStorage.getItem('toxic-theme')).toBe('light');
  });

  it('keeps the path of the sprite and changes only the symbol',
     async function () {
       win = await page(false);

       button().click();

       var href = button().querySelector('use').getAttribute('href');
       expect(href).toBe('/static/sprite.svg#sun');
     });

  it('takes the value from the switch of the settings page',
     async function () {
       win = await page(false);

       var input = win.document.querySelector('[data-theme-switch]');
       input.click();

       expect(win.document.documentElement.dataset.theme).toBe('dark');
     });

  it('marks the switch when the theme comes from somewhere else',
     async function () {
       win = await page(false);

       button().click();

       expect(win.document.querySelector('[data-theme-switch]').checked)
         .toBe(true);
     });
});
