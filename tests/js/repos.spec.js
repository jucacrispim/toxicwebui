describe('repos.js', function () {
  'use strict';

  var HTML = [
    '<label class="search">',
    '  <input type="search" data-list-filter>',
    '</label>',
    '<article data-list-row data-name="tupi"></article>',
    '<article data-list-row data-name="caged"></article>',
    '<article data-list-row data-name="llm-bridge"></article>'
  ].join('\n');

  var win;

  function cards() {
    return win.document.querySelectorAll('[data-list-row]');
  }

  function shown() {
    return Array.prototype.filter.call(cards(), function (card) {
      return !card.hidden;
    }).map(function (card) { return card.dataset.name; });
  }

  function filter(term) {
    var input = win.document.querySelector('[data-list-filter]');
    input.value = term;
    input.dispatchEvent(new win.Event('input', { bubbles: true }));
  }

  beforeEach(async function () {
    win = await toxicPage({ html: HTML, scripts: ['repos'] });
  });

  afterEach(toxicCleanup);

  it('shows everything at the start', function () {
    expect(shown()).toEqual(['tupi', 'caged', 'llm-bridge']);
  });

  it('hides the cards that do not match', function () {
    filter('ca');

    expect(shown()).toEqual(['caged']);
  });

  it('ignores the case of the term', function () {
    filter('LLM');

    expect(shown()).toEqual(['llm-bridge']);
  });

  it('ignores the spaces around the term', function () {
    filter('  tupi  ');

    expect(shown()).toEqual(['tupi']);
  });

  it('brings the cards back on an empty term', function () {
    filter('ca');
    filter('');

    expect(shown()).toEqual(['tupi', 'caged', 'llm-bridge']);
  });

  it('shows nothing when no card matches', function () {
    filter('nope');

    expect(shown()).toEqual([]);
  });

  it('leaves an input that is not a filter alone', async function () {
    // every page loads the script, so a search field of another page is not
    // a filter of this one
    var other = win.document.createElement('input');
    other.type = 'search';
    win.document.body.appendChild(other);

    other.value = 'nope';
    other.dispatchEvent(new win.Event('input', { bubbles: true }));

    expect(shown()).toEqual(['tupi', 'caged', 'llm-bridge']);
  });
});
