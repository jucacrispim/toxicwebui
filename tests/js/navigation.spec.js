describe('navigation.js', function () {
  'use strict';

  // the fixture is all the spec needs on the page: the links are created per
  // spec, because a swap replaces the body and takes them with it
  var HTML = '<div class="main"><h1>Repositories</h1></div>';

  var PAGE = '/juca/tupi/waterfall';
  var HOME = '/';

  // where the iframe of the helper lives, so a spec can serve its own url
  var HERE = window.location.pathname.replace(/[^/]*$/, '') + 'blank.html';

  var win;
  var calls;

  function page(title, heading) {
    return [
      '<!doctype html><html><head><title>', title, '</title></head>',
      '<body><div class="main"><h1>', heading, '</h1></div></body>',
      '</html>'
    ].join('');
  }

  // one entry per url: a string answers every call, a list answers one call
  // per item and repeats the last one
  function stubFetch(frameWindow, pages) {
    var found = [];
    var queues = {};

    Object.keys(pages).forEach(function (url) {
      queues[url] = [].concat(pages[url]);
    });

    frameWindow.fetch = function (url) {
      found.push(url);

      var queue = queues[url];
      if (!queue || !queue.length) {
        return Promise.reject(new Error('nothing served for ' + url));
      }

      var body = queue.length > 1 ? queue.shift() : queue[0];
      return Promise.resolve({
        ok: true,
        status: 200,
        text: function () { return Promise.resolve(body); }
      });
    };

    return found;
  }

  // navigation.js asks the parser whether it understands the cross-document
  // rule. The chrome of the runner does, so the real answer would stop the
  // shim at load and every spec here would pass without running it: no rules
  // means "the parser dropped the at-rule", the answer the firefox of the
  // user gives
  function fakeParser(frameWindow, rules) {
    var style = { sheet: { cssRules: rules } };

    frameWindow.document.implementation.createHTMLDocument = function () {
      return {
        createElement: function () { return style; },
        head: { append: function () {} }
      };
    };
  }

  function fakeTransition(frameWindow) {
    Object.defineProperty(frameWindow.document, 'startViewTransition', {
      value: function (update) {
        update();
        return { finished: Promise.resolve() };
      },
      configurable: true
    });
  }

  function prepare(pages, options) {
    options = options || {};

    return function (frameWindow) {
      var absolute = {};

      Object.keys(pages).forEach(function (path) {
        absolute[frameWindow.location.origin + path] = pages[path];
      });
      calls = stubFetch(frameWindow, absolute);

      fakeParser(frameWindow, options.parses ? [{}] : []);
      if (options.transition === false) {
        Object.defineProperty(frameWindow.document, 'startViewTransition', {
          value: undefined,
          configurable: true
        });
      } else {
        fakeTransition(frameWindow);
      }

      // the default action of a click runs after the listeners of the
      // document, so a click that the shim ignores would take the iframe away
      // in the middle of the spec. window is the last node of the bubble path
      frameWindow.addEventListener('click', function (ev) {
        ev.preventDefault();
      });
    };
  }

  async function shim(pages, options) {
    return toxicPage({
      html: HTML,
      scripts: ['ui', 'navigation'],
      before: prepare(pages || {}, options)
    });
  }

  function anchor(path, attributes) {
    var link = win.document.createElement('a');
    link.href = path;

    Object.keys(attributes || {}).forEach(function (name) {
      if (name === 'noroute') {
        link.dataset.noroute = attributes[name];
        return;
      }
      link.setAttribute(name, attributes[name]);
    });

    win.document.body.appendChild(link);
    return link;
  }

  function click(link, init) {
    link.dispatchEvent(new win.MouseEvent('click', Object.assign(
      { bubbles: true, cancelable: true, button: 0 }, init || {})));
  }

  function hover(link) {
    link.dispatchEvent(new win.Event('pointerover', { bubbles: true }));
  }

  function heading() {
    return win.document.querySelector('.main h1').textContent;
  }

  function pageshow(frameWindow, persisted) {
    var event;

    try {
      event = new frameWindow.PageTransitionEvent('pageshow',
                                                  { persisted: persisted });
    } catch (err) {
      event = new frameWindow.Event('pageshow');
      Object.defineProperty(event, 'persisted', { value: persisted });
    }

    frameWindow.dispatchEvent(event);
  }

  afterEach(toxicCleanup);

  it('swaps the body and the title on a click', async function () {
    win = await shim({ [PAGE]: page('Waterfall', 'tupi') });

    click(anchor(PAGE));
    await toxicFlush();

    expect(heading()).toBe('tupi');
    expect(win.document.title).toBe('Waterfall');
  });

  it('pushes the url of the page it swapped in', async function () {
    win = await shim({ [PAGE]: page('Waterfall', 'tupi') });

    click(anchor(PAGE));
    await toxicFlush();

    expect(win.location.pathname).toBe(PAGE);
  });

  it('moves the focus to the heading of the new page', async function () {
    win = await shim({ [PAGE]: page('Waterfall', 'tupi') });

    click(anchor(PAGE));
    await toxicFlush();

    expect(win.document.querySelector('.main h1').getAttribute('tabindex'))
      .toBe('-1');
  });

  it('leaves a click with a modifier to the browser', async function () {
    win = await shim({ [PAGE]: page('Waterfall', 'tupi') });

    ['ctrlKey', 'metaKey', 'shiftKey', 'altKey'].forEach(function (name) {
      var init = {};
      init[name] = true;
      click(anchor(PAGE), init);
    });
    await toxicFlush();

    expect(calls.length).toBe(0);
  });

  it('leaves a middle click to the browser', async function () {
    win = await shim({ [PAGE]: page('Waterfall', 'tupi') });

    click(anchor(PAGE), { button: 1 });
    await toxicFlush();

    expect(calls.length).toBe(0);
  });

  it('leaves a link to another tab to the browser', async function () {
    win = await shim({ [PAGE]: page('Waterfall', 'tupi') });

    click(anchor(PAGE, { target: '_blank' }));
    await toxicFlush();

    expect(calls.length).toBe(0);
  });

  it('leaves a download to the browser', async function () {
    win = await shim({ [PAGE]: page('Waterfall', 'tupi') });

    click(anchor(PAGE, { download: '' }));
    await toxicFlush();

    expect(calls.length).toBe(0);
  });

  it('leaves a link marked as no route to the browser', async function () {
    win = await shim({ [PAGE]: page('Waterfall', 'tupi') });

    click(anchor(PAGE, { noroute: '1' }));
    await toxicFlush();

    expect(calls.length).toBe(0);
  });

  it('leaves another origin to the browser', async function () {
    win = await shim({ [PAGE]: page('Waterfall', 'tupi') });

    click(anchor('https://example.com/tupi'));
    await toxicFlush();

    expect(calls.length).toBe(0);
  });

  it('leaves a file under /static to the browser', async function () {
    win = await shim({ [PAGE]: page('Waterfall', 'tupi') });

    click(anchor('/static/style.css'));
    await toxicFlush();

    expect(calls.length).toBe(0);
  });

  it('leaves the page it is already on to the browser', async function () {
    win = await shim({ [HERE]: page('Blank', 'back') });

    click(anchor(HERE));
    await toxicFlush();

    expect(calls.length).toBe(0);
  });

  it('leaves a click that was already handled to the handler', async function () {
    win = await shim({ [PAGE]: page('Waterfall', 'tupi') });

    var link = anchor(PAGE);
    link.addEventListener('click', function (ev) { ev.preventDefault(); });
    click(link);
    await toxicFlush();

    expect(calls.length).toBe(0);
    expect(heading()).toBe('Repositories');
  });

  it('falls back to a real navigation when the fetch fails', async function () {
    win = await shim({});

    // the document is replaced, so the handle to the frame has to be taken
    // before it happens
    var frame = win.__frame;
    click(anchor(PAGE));

    await toxicWaitFor(function () {
      return frame.contentWindow.location.pathname === PAGE;
    });

    expect(frame.contentWindow.location.pathname).toBe(PAGE);
  });

  it('asks the server again on a second visit', async function () {
    win = await shim({
      [PAGE]: [page('Waterfall', 'stale'), page('Waterfall', 'fresh')],
      [HOME]: page('Repositories', 'repos')
    });

    click(anchor(PAGE));
    await toxicFlush();
    expect(heading()).toBe('stale');

    click(anchor(HOME));
    await toxicFlush();

    click(anchor(PAGE));
    await toxicFlush();

    expect(calls.length).toBe(3);
    expect(heading()).toBe('fresh');
  });

  it('reuses the fetch of the hover that came before the click',
     async function () {
       win = await shim({ [PAGE]: page('Waterfall', 'tupi') });

       var link = anchor(PAGE);
       hover(link);
       await toxicFlush();

       expect(calls.length).toBe(1);

       click(link);
       await toxicFlush();

       expect(calls.length).toBe(1);
       expect(heading()).toBe('tupi');
     });

  it('does not prefetch another origin or a static file', async function () {
    win = await shim({ [PAGE]: page('Waterfall', 'tupi') });

    hover(anchor('https://example.com/tupi'));
    hover(anchor('/static/style.css'));
    await toxicFlush();

    expect(calls.length).toBe(0);
  });

  it('swaps the body on the back button', async function () {
    win = await shim({ [HERE]: page('Blank', 'back') });

    win.dispatchEvent(new win.PopStateEvent('popstate'));
    await toxicFlush();

    expect(heading()).toBe('back');
    expect(win.location.pathname).toBe(HERE);
  });

  it('reloads a document restored from the back/forward cache',
     async function () {
       win = await toxicPage({
         html: '<div class="marker">stale</div>',
         scripts: ['navigation'],
         before: prepare({})
       });

       var frame = win.__frame;
       pageshow(win, true);

       await toxicWaitFor(function () {
         return !frame.contentWindow.document.querySelector('.marker');
       });

       expect(frame.contentWindow.document.querySelector('.marker'))
         .toBeNull();
     });

  it('leaves a normal pageshow alone', async function () {
    win = await toxicPage({
      html: '<div class="marker">fresh</div>',
      scripts: ['navigation'],
      before: prepare({})
    });

    pageshow(win, false);
    await toxicFlush();

    expect(win.document.querySelector('.marker')).not.toBeNull();
  });

  it('does nothing where the browser parses the at-rule', async function () {
    win = await shim({ [PAGE]: page('Waterfall', 'tupi') }, { parses: true });

    click(anchor(PAGE));
    await toxicFlush();

    expect(calls.length).toBe(0);
    expect(heading()).toBe('Repositories');
  });

  it('does nothing where the browser has no view transition',
     async function () {
       win = await shim({ [PAGE]: page('Waterfall', 'tupi') },
                        { transition: false });

       click(anchor(PAGE));
       await toxicFlush();

       expect(calls.length).toBe(0);
     });

  describe('the scripts of the body it swaps in', function () {
    // a script that comes from the parser does not run when the node is put
    // in the document, so the page paints itself only if the shim runs it
    function scriptsPage(scripts) {
      return [
        '<!doctype html><html><head><title>Scripts</title></head><body>',
        '<div class="main"><h1>build</h1></div>',
        scripts.join(''),
        '</body></html>'
      ].join('');
    }

    it('runs the scripts marked as page scripts', async function () {
      win = await shim({ [PAGE]: scriptsPage([
        '<script data-page>window.__ran = ["page"]</script>'
      ]) });

      click(anchor(PAGE));
      await toxicFlush();

      expect(win.__ran).toEqual(['page']);
    });

    it('leaves the global scripts alone', async function () {
      // actions.js and navigation.js listen on the document: running them
      // again would double every handler they registered
      win = await shim({ [PAGE]: scriptsPage([
        '<script>window.__ran = ["global"]</script>'
      ]) });

      click(anchor(PAGE));
      await toxicFlush();

      expect(win.__ran).toBeUndefined();
    });

    it('runs them in the order they appear', async function () {
      win = await shim({ [PAGE]: scriptsPage([
        '<script data-page>window.__order = ["first"]</script>',
        '<script data-page>window.__order.push("second")</script>'
      ]) });

      click(anchor(PAGE));
      await toxicFlush();

      expect(win.__order).toEqual(['first', 'second']);
    });

    it('closes the stream of the page that is leaving', async function () {
      win = await shim({ [PAGE]: page('Waterfall', 'tupi') });

      var left = 0;
      win.TOXIC.leave = function () { left += 1; };

      click(anchor(PAGE));
      await toxicFlush();

      expect(left).toBe(1);
    });
  });
});
