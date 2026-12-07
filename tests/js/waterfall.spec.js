describe('waterfall.js', function () {
  'use strict';

  var HTML = [
    '<table class="waterfall" data-stream-url="/juca/tupi/stream"',
    '       data-rerun-url="/juca/tupi/waterfall/rerun">',
    '  <thead>',
    '    <tr>',
    '      <th class="wf-commit">Buildset</th>',
    '      <th data-builder="b1">build</th>',
    '      <th data-builder="b2">lint</th>',
    '    </tr>',
    '  </thead>',
    '  <tbody></tbody>',
    '</table>'
  ].join('\n');

  var win;

  function build(builderId, status, totalTime) {
    return {
      builder: { id: builderId, name: builderId },
      status: status || 'success',
      total_time: totalTime === undefined ? '0:01:20' : totalTime
    };
  }

  function buildset(overrides) {
    return Object.assign({
      id: 'bs1',
      title: 'Fix the symlink escape',
      branch: 'master',
      commit: '8f3a2c1aabbccdd',
      total_time: '0:04:56',
      started: '',
      builds: [build('b1')]
    }, overrides || {});
  }

  function row() {
    return win.document.querySelector('tr[data-buildset]');
  }

  function cells() {
    return row().querySelectorAll('td[data-builder]');
  }

  async function page() {
    return toxicPage({ html: HTML, scripts: ['ui', 'waterfall'] });
  }

  beforeEach(async function () {
    win = await page();
  });

  afterEach(toxicCleanup);

  describe('a new buildset', function () {
    beforeEach(function () {
      win.TOXIC.addBuildset(buildset());
    });

    it('renders the commit line', function () {
      expect(row().dataset.buildset).toBe('bs1');
      expect(row().querySelector('.wf-title').textContent)
        .toBe('Fix the symlink escape');
      expect(row().querySelector('.branch').textContent).toContain('master');
    });

    it('shortens the commit and keeps the whole one in the button', function () {
      var mono = row().querySelector('.mono');

      expect(mono.textContent).toBe('8f3a2c1a');
      expect(mono.textContent.length).toBe(8);

      var button = row().querySelector('.wf-meta [data-rerun]');
      expect(button.dataset.namedTree).toBe('8f3a2c1aabbccdd');
      expect(button.dataset.branch).toBe('master');
      expect(button.dataset.builder).toBe('');
    });

    it('writes the duration of a finished buildset', function () {
      expect(row().querySelector('.wf-time').textContent).toBe('4m 56s');
      expect(row().querySelector('.wf-duration').dataset.since)
        .toBeUndefined();
    });

    it('makes a cell per builder, in the order of the head', function () {
      expect(cells().length).toBe(2);
      expect(cells()[0].dataset.builder).toBe('b1');
      expect(cells()[1].dataset.builder).toBe('b2');
    });

    it('shows a square where there is a build and a rerun where there is not',
       function () {
         expect(cells()[0].querySelector('.square')).not.toBeNull();
         expect(cells()[1].querySelector('.square')).toBeNull();

         var button = cells()[1].querySelector('[data-rerun]');
         expect(button.dataset.builder).toBe('b2');
       });

    it('colours the square by the status', function () {
      var square = cells()[0].querySelector('.square');

      expect(square.dataset.status).toBe('success');
      expect(square.title).toBe('b1 \u00b7 success \u00b7 1m 20s');
    });

    it('keeps the gear slot, off, on a build that is not running',
       function () {
         var gear = cells()[0].querySelector('.gear');

         // the slot is what keeps the square from jumping sideways
         expect(gear).not.toBeNull();
         expect(gear.classList.contains('is-on')).toBe(false);
       });

    it('turns the gear on a running build', function () {
      win.TOXIC.addBuildset(buildset({
        id: 'bs2',
        builds: [build('b1', 'running', '')]
      }));

      var first = win.document.querySelector('tr[data-buildset="bs2"]');
      var gear = first.querySelector('td[data-builder="b1"] .gear');

      expect(gear.classList.contains('is-on')).toBe(true);
      expect(first.querySelector('.square').classList.contains('is-running'))
        .toBe(true);
    });

    it('paints a pending build instead of leaving it blank', function () {
      // pending is queued, so it has a colour: there is no skipped status
      win.TOXIC.addBuildset(buildset({
        id: 'bs2',
        builds: [build('b1', 'pending', '')]
      }));

      var first = win.document.querySelector('tr[data-buildset="bs2"]');
      var square = first.querySelector('.square');

      expect(square.dataset.status).toBe('pending');
      expect(square.classList.contains('is-pending')).toBe(false);
    });

    it('counts a running buildset from its start', function () {
      win.TOXIC.addBuildset(buildset({
        id: 'bs2',
        total_time: '',
        started: '0 12 07 03:00:00 2026 +0000'
      }));

      var span = win.document.querySelector(
        'tr[data-buildset="bs2"] .wf-duration');

      expect(span.dataset.since).toBe('1796612400');
      expect(span.querySelector('.wf-time').textContent)
        .toMatch(/^\d+[hms]/);
    });

    it('lands on top', function () {
      win.TOXIC.addBuildset(buildset({ id: 'bs2' }));

      var rows = win.document.querySelectorAll('tr[data-buildset]');
      expect(rows.length).toBe(2);
      expect(rows[0].dataset.buildset).toBe('bs2');
      expect(rows[0].classList.contains('is-new')).toBe(true);
    });

    it('ignores the same buildset twice', function () {
      win.TOXIC.addBuildset(buildset());

      expect(win.document.querySelectorAll('tr[data-buildset]').length)
        .toBe(1);
    });
  });

  describe('patching a build', function () {
    beforeEach(function () {
      win.TOXIC.addBuildset(buildset());
    });

    it('moves the square to the new status and turns the gear', function () {
      win.TOXIC.patchBuild({
        builder: { id: 'b1' },
        status: 'running',
        total_time: '0:00:10',
        buildset: { id: 'bs1' }
      });

      var cell = cells()[0];
      expect(cell.querySelector('.square').dataset.status).toBe('running');
      expect(cell.querySelector('.gear').classList.contains('is-on'))
        .toBe(true);
    });

    it('turns the gear off when the build is done', function () {
      // the event carries the builder, name included, like the master sends it
      win.TOXIC.patchBuild({
        builder: { id: 'b1', name: 'b1' },
        status: 'running',
        total_time: '',
        buildset: { id: 'bs1' }
      });
      win.TOXIC.patchBuild({
        builder: { id: 'b1', name: 'b1' },
        status: 'fail',
        total_time: '0:00:48',
        buildset: { id: 'bs1' }
      });

      var cell = cells()[0];
      expect(cell.querySelector('.gear').classList.contains('is-on'))
        .toBe(false);
      expect(cell.querySelector('.square').dataset.status).toBe('fail');
      expect(cell.querySelector('.square').title)
        .toBe('b1 \u00b7 fail \u00b7 48s');
    });

    it('does not leave two squares behind', function () {
      win.TOXIC.patchBuild({
        builder: { id: 'b1' },
        status: 'running',
        total_time: '',
        buildset: { id: 'bs1' }
      });

      expect(cells()[0].querySelectorAll('.square').length).toBe(1);
      expect(cells()[0].querySelectorAll('.gear').length).toBe(1);
    });

    it('ignores a buildset that is not on the page', function () {
      win.TOXIC.patchBuild({
        builder: { id: 'b1' },
        status: 'fail',
        total_time: '',
        buildset: { id: 'gone' }
      });

      expect(cells()[0].querySelector('.square').dataset.status)
        .toBe('success');
    });

    it('ignores a builder without a column', function () {
      win.TOXIC.patchBuild({
        builder: { id: 'b9' },
        status: 'fail',
        total_time: '',
        buildset: { id: 'bs1' }
      });

      expect(win.document.querySelector('td[data-builder="b9"]'))
        .toBeNull();
    });
  });

  describe('patching a buildset', function () {
    beforeEach(function () {
      win.TOXIC.addBuildset(buildset({
        id: 'bs2',
        total_time: '',
        started: '0 12 07 03:00:00 2026 +0000'
      }));
    });

    it('freezes the duration when it finishes', function () {
      win.TOXIC.patchBuildset({ id: 'bs2', total_time: '0:05:10',
                                started: '' });

      var span = win.document.querySelector(
        'tr[data-buildset="bs2"] .wf-duration');

      expect(span.dataset.since).toBeUndefined();
      expect(span.querySelector('.wf-time').textContent).toBe('5m 10s');
    });

    it('keeps counting while it runs', function () {
      win.TOXIC.patchBuildset({ id: 'bs2', total_time: '',
                                started: '0 12 07 03:00:00 2026 +0000' });

      var span = win.document.querySelector(
        'tr[data-buildset="bs2"] .wf-duration');

      expect(span.dataset.since).toBe('1796612400');
    });

    it('ignores a buildset that is not on the page', function () {
      win.TOXIC.patchBuildset({ id: 'gone', total_time: '0:01:00' });

      expect(win.document.querySelector('tr[data-buildset="gone"]'))
        .toBeNull();
    });

    it('keeps the clock of a buildset with nothing new', function () {
      // no total_time and no start means the event says nothing, and the
      // row keeps the clock it had
      var before = win.document.querySelector(
        'tr[data-buildset="bs2"] .wf-duration');

      win.TOXIC.patchBuildset({ id: 'bs2', total_time: '', started: '' });

      expect(win.document.querySelector(
        'tr[data-buildset="bs2"] .wf-duration')).toBe(before);
    });
  });
});
