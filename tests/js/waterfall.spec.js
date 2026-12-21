describe('waterfall.js', function () {
  'use strict';

  var HTML = [
    '<table class="waterfall" data-stream-url="/juca/tupi/stream"',
    '       data-rerun-url="/juca/tupi/waterfall/rerun"',
    '       data-build-url="/juca/tupi/build/"',
    '       data-cancel-url="/juca/tupi/buildset/">',
    '  <thead>',
    '    <tr>',
    '      <th class="wf-commit">Buildset</th>',
    '      <th data-builder="b1"><span class="builder-chip">build</span></th>',
    '      <th data-builder="b2"><span class="builder-chip">lint</span></th>',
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
      total_time: totalTime === undefined ? '0:01:20' : totalTime,
      uuid: 'bu-' + builderId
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

    it('links the square and the block to the page of the build', function () {
      // the two shapes of the cell are the two ways into the build, so both
      // are links to the same page
      expect(cells()[0].querySelector('.square').getAttribute('href'))
        .toBe('/juca/tupi/build/bu-b1');
      expect(cells()[0].querySelector('.wf-build').getAttribute('href'))
        .toBe('/juca/tupi/build/bu-b1');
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

    it('slides the rows below out of its way', function () {
      // the fixture lives in a hidden iframe, so every rect is zero, the
      // same as a page that never painted. The stub gives the new row a
      // height for the two measurements
      var calls = 0;
      win.Element.prototype.getBoundingClientRect = function () {
        calls += 1;
        return { top: calls < 2 ? 0 : 40, left: 0, right: 0, bottom: 0,
                 width: 0, height: 0 };
      };

      win.TOXIC.addBuildset(buildset({ id: 'bs2' }));

      var old = win.document.querySelector('tr[data-buildset="bs1"]');
      expect(old.classList.contains('is-pushed')).toBe(true);
      expect(old.style.getPropertyValue('--row-push')).toBe('40.0px');
    });

    it('lets the row go once the slide is over', function () {
      var calls = 0;
      win.Element.prototype.getBoundingClientRect = function () {
        calls += 1;
        return { top: calls < 2 ? 0 : 40, left: 0, right: 0, bottom: 0,
                 width: 0, height: 0 };
      };

      win.TOXIC.addBuildset(buildset({ id: 'bs2' }));

      var old = win.document.querySelector('tr[data-buildset="bs1"]');
      old.dispatchEvent(new win.Event('animationend'));

      expect(old.classList.contains('is-pushed')).toBe(false);
      expect(old.style.getPropertyValue('--row-push')).toBe('');
    });

    it('ignores the same buildset twice', function () {
      win.TOXIC.addBuildset(buildset());

      expect(win.document.querySelectorAll('tr[data-buildset]').length)
        .toBe(1);
    });
  });

  describe('the blocks of the big screen', function () {
    function withSteps() {
      var b = build('b1');
      b.number = 162;
      b.uuid = 'bu1';
      b.steps = [{ name: 'Linter checks', status: 'success', uuid: 's1',
                   total_time: '0:01:20' },
                 { name: 'Unit tests', status: 'fail', uuid: 's2',
                   total_time: '0:04:05' }];
      return b;
    }

    function blocks() {
      return row().querySelectorAll('.wf-blocks');
    }

    function steps() {
      return row().querySelectorAll('.wf-step');
    }

    beforeEach(function () {
      win.TOXIC.addBuildset(buildset({ builds: [withSteps()] }));
    });

    it('draws the build as a block with its number and its status',
       function () {
         var head = row().querySelector('.wf-build');

         expect(head.dataset.status).toBe('success');
         expect(head.dataset.build).toBe('bu1');
         expect(head.querySelector('.wf-build-title').textContent)
           .toBe('Build #162');
         expect(head.querySelector('.wf-build-status').textContent)
           .toBe('passing');
       });

    it('stacks one block per step, in order', function () {
      var list = steps();

      expect(list.length).toBe(2);
      expect(list[0].querySelector('.wf-step-name').textContent)
        .toBe('Linter checks');
      expect(list[1].querySelector('.wf-step-name').textContent)
        .toBe('Unit tests');
    });

    it('makes each step a link to its page', function () {
      var list = steps();

      expect(list[0].tagName).toBe('A');
      expect(list[0].getAttribute('href')).toBe(
        '/juca/tupi/build/bu1/step/s1');
      expect(list[1].getAttribute('href')).toBe(
        '/juca/tupi/build/bu1/step/s2');
    });

    it('paints each step with its own status', function () {
      expect(steps()[1].dataset.status).toBe('fail');
      expect(steps()[1].querySelector('.wf-step-status').textContent)
        .toBe('failing');
    });

    it('writes the duration of a finished step', function () {
      expect(steps()[0].querySelector('.wf-step-time').textContent)
        .toBe('1m 20s');
      expect(steps()[1].querySelector('.wf-step-time').textContent)
        .toBe('4m 5s');
    });

    it('counts the duration of a running build from its start', function () {
      var b = build('b1', 'running', '');
      b.started = '0 12 07 03:00:00 2026 +0000';
      win.TOXIC.addBuildset(buildset({ id: 'bs2', builds: [b] }));

      var span = win.document.querySelector(
        'tr[data-buildset="bs2"] .wf-build-time');

      expect(span.dataset.since).toBe('1796612400');
      expect(span.textContent).toMatch(/^\d+[hms]/);
    });

    it('counts the duration of a running step from its start', function () {
      win.TOXIC.addBuildset(buildset({
        id: 'bs2',
        builds: [{ builder: { id: 'b1' }, status: 'running',
                   total_time: '', number: 163, uuid: 'bu2',
                   steps: [{ name: 'Deploy', status: 'running', uuid: 's9',
                             total_time: '',
                             started: '0 12 07 03:00:00 2026 +0000' }] }]
      }));

      var span = win.document.querySelector('[data-step="s9"] .wf-step-time');

      expect(span.dataset.since).toBe('1796612400');
      expect(span.textContent).toMatch(/^\d+[hms]/);
    });

    it('writes the duration of the build in its block', function () {
      expect(row().querySelector('.wf-build-time').textContent)
        .toBe('1m 20s');
    });

    it('leaves a running build without a duration', function () {
      win.TOXIC.addBuildset(buildset({
        id: 'bs2',
        builds: [build('b1', 'running', '')]
      }));

      var head = win.document.querySelector(
        'tr[data-buildset="bs2"] .wf-build');
      expect(head.querySelector('.wf-build-time')).toBeNull();
    });

    it('leaves a running step without a duration', function () {
      // total_time is empty until the step ends, and an empty node would
      // leave a gap between the name and the status
      win.TOXIC.addBuildset(buildset({
        id: 'bs2',
        builds: [{ builder: { id: 'b1' }, status: 'running', total_time: '',
                   number: 163, uuid: 'bu2',
                   steps: [{ name: 'Deploy', status: 'running', uuid: 's9',
                             total_time: '' }] }]
      }));

      var node = win.document.querySelector('[data-step="s9"]');
      expect(node.querySelector('.wf-step-time')).toBeNull();
    });

    it('fills the duration of a step that ends after it was drawn',
       function () {
         win.TOXIC.addBuildset(buildset({
           id: 'bs2',
           builds: [{ builder: { id: 'b1' }, status: 'running',
                      total_time: '', number: 163, uuid: 'bu2',
                      steps: [{ name: 'Deploy', status: 'running',
                                uuid: 's9', total_time: '' }] }]
         }));

         win.TOXIC.patchStep({ uuid: 's9', status: 'success',
                               total_time: '0:00:42' });

         var node = win.document.querySelector('[data-step="s9"]');
         var time = node.querySelector('.wf-step-time');
         expect(time.textContent).toBe('42s');
         expect(time.dataset.since).toBeUndefined();
         expect(node.querySelector('.wf-step-status').textContent)
           .toBe('passing');
       });

    it('keeps the square of the small screen beside the blocks', function () {
      expect(cells()[0].querySelector('.wf-flat .square')).not.toBeNull();
      expect(blocks().length).toBe(1);
    });

    it('marks a step that arrived with the build and not the ones already here',
       function () {
         win.TOXIC.patchBuild({
           builder: { id: 'b1' }, status: 'running', total_time: '',
           buildset: { id: 'bs1' }, number: 162, uuid: 'bu1',
           steps: [{ name: 'Linter checks', status: 'success', uuid: 's1' },
                   { name: 'Deploy', status: 'running', uuid: 's3' }]
         });

         var arrived = win.document.querySelector('[data-step="s3"]');
         var kept = win.document.querySelector('[data-step="s1"]');

         expect(arrived.classList.contains('is-new')).toBe(true);
         expect(kept.classList.contains('is-new')).toBe(false);
       });

    it('replaces the blocks on a build patch instead of adding more',
       function () {
         win.TOXIC.patchBuild({
           builder: { id: 'b1' }, status: 'fail', total_time: '0:00:48',
           buildset: { id: 'bs1' }, number: 162, uuid: 'bu1',
           steps: [{ name: 'Linter checks', status: 'success', uuid: 's1' }]
         });

         expect(blocks().length).toBe(1);
         expect(steps().length).toBe(1);
         expect(row().querySelector('.wf-build').dataset.status).toBe('fail');
       });

    it('patches one step block by its uuid', function () {
      win.TOXIC.patchStep({ uuid: 's2', status: 'success' });

      var node = win.document.querySelector('[data-step="s2"]');
      expect(node.dataset.status).toBe('success');
      expect(node.querySelector('.wf-step-status').textContent)
        .toBe('passing');
    });

    it('leaves a step that is not on the page alone', function () {
      win.TOXIC.patchStep({ uuid: 'nope', status: 'running' });

      expect(win.document.querySelector('[data-step="nope"]')).toBeNull();
      expect(steps()[1].dataset.status).toBe('fail');
    });

    it('draws a step that arrived with its whole build', function () {
      // the master creates the step when it starts, so the first event of a
      // step has no block here to be found by the uuid
      win.TOXIC.patchStep({
        uuid: 's3',
        status: 'running',
        build: {
          builder: { id: 'b1' }, status: 'running', total_time: '',
          number: 162, uuid: 'bu1', buildset: { id: 'bs1' },
          steps: [{ name: 'Deploy', status: 'running', uuid: 's3' }]
        }
      });

      var node = row().querySelector('[data-step="s3"]');
      expect(node).not.toBeNull();
      expect(node.dataset.status).toBe('running');
      expect(node.querySelector('.wf-step-name').textContent).toBe('Deploy');
      // the header of the build comes from the same event
      expect(row().querySelector('.wf-build').dataset.status).toBe('running');
    });

    it('does not duplicate the blocks of a step that was already drawn',
       function () {
         win.TOXIC.patchStep({
           uuid: 's3',
           status: 'running',
           build: {
             builder: { id: 'b1' }, status: 'running', total_time: '',
             number: 162, uuid: 'bu1', buildset: { id: 'bs1' },
             steps: [{ name: 'Deploy', status: 'running', uuid: 's3' }]
           }
         });
         win.TOXIC.patchStep({ uuid: 's3', status: 'fail' });

         expect(blocks().length).toBe(1);
         expect(steps().length).toBe(1);
         expect(steps()[0].dataset.status).toBe('fail');
       });
  });

  describe('the head of a column', function () {
    function chip(builderId) {
      return win.document.querySelector(
        'th[data-builder="' + builderId + '"] .builder-chip');
    }

    it('paints the column with the newest build', function () {
      win.TOXIC.addBuildset(buildset());

      expect(chip('b1').dataset.status).toBe('success');
    });

    it('leaves a column without a build alone', function () {
      win.TOXIC.addBuildset(buildset());

      expect(chip('b2').dataset.status).toBeUndefined();
    });

    it('follows the build that changes', function () {
      win.TOXIC.addBuildset(buildset());

      win.TOXIC.patchBuild({
        builder: { id: 'b1' }, status: 'running', total_time: '',
        buildset: { id: 'bs1' }
      });

      expect(chip('b1').dataset.status).toBe('running');
    });

    it('keeps the colour of the row that is on top', function () {
      win.TOXIC.addBuildset(buildset());
      win.TOXIC.addBuildset(buildset({
        id: 'bs2', builds: [build('b1', 'fail')]
      }));

      expect(chip('b1').dataset.status).toBe('fail');

      // an event of a row below the first one does not reach the head
      win.TOXIC.patchBuild({
        builder: { id: 'b1' }, status: 'success', total_time: '',
        buildset: { id: 'bs1' }
      });

      expect(chip('b1').dataset.status).toBe('fail');
    });

    it('drops the colour of a build with nothing to report', function () {
      win.TOXIC.addBuildset(buildset());

      win.TOXIC.patchBuild({
        builder: { id: 'b1' }, status: 'no builds', total_time: '',
        buildset: { id: 'bs1' }
      });

      expect(chip('b1').dataset.status).toBeUndefined();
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

    it('reloads when a builder has no column', async function () {
      // a new builder changes the shape of the table, and only the server
      // knows where its column goes
      win.TOXIC.patchBuild({
        builder: { id: 'b9', name: 'deploy' },
        status: 'fail',
        total_time: '',
        buildset: { id: 'bs1' }
      });

      // a reload drops the document the fixture was written into
      await toxicWaitFor(function () {
        return win.document.querySelector('.waterfall') === null;
      });

      expect(win.document.querySelector('.waterfall')).toBeNull();
    });
  });

  describe('a buildset with a new builder', function () {
    it('reloads because the column is not on the page', async function () {
      win.TOXIC.addBuildset(buildset({
        id: 'bs2',
        builds: [build('b9', 'success')]
      }));

      // a reload drops the document the fixture was written into
      await toxicWaitFor(function () {
        return win.document.querySelector('.waterfall') === null;
      });

      expect(win.document.querySelector('.waterfall')).toBeNull();
    });

    it('keeps the page when every builder has a column', function () {
      win.TOXIC.addBuildset(buildset({
        id: 'bs2',
        builds: [build('b1', 'success')]
      }));

      expect(win.document.querySelector('.waterfall')).not.toBeNull();
      var rows = win.document.querySelectorAll('tr[data-buildset]');
      expect(rows.length).toBe(1);
      expect(rows[0].dataset.buildset).toBe('bs2');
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

  describe('cancel', function () {
    it('puts a cancel in the cell of a running build', function () {
      win.TOXIC.addBuildset(buildset({
        builds: [build('b1', 'running', '')]
      }));

      var button = cells()[0].querySelector('.cancel');

      expect(button).not.toBeNull();
      expect(button.dataset.cancel).toBe('build');
      expect(button.dataset.url).toBe('/juca/tupi/build/bu-b1/cancel');
    });

    it('leaves a finished build without a cancel', function () {
      win.TOXIC.addBuildset(buildset());

      expect(cells()[0].querySelector('.cancel')).toBeNull();
    });

    it('puts a cancel in the row of a running buildset', function () {
      win.TOXIC.addBuildset(buildset({
        builds: [build('b1', 'pending', '')]
      }));

      var button = row().querySelector('.wf-meta .cancel');

      expect(button).not.toBeNull();
      expect(button.dataset.cancel).toBe('buildset');
      expect(button.dataset.url).toBe('/juca/tupi/buildset/bs1/cancel');
    });

    it('leaves a finished buildset without a cancel', function () {
      win.TOXIC.addBuildset(buildset());

      expect(row().querySelector('.wf-meta .cancel')).toBeNull();
    });

    it('takes the cancel away when the build ends', function () {
      win.TOXIC.addBuildset(buildset({
        builds: [build('b1', 'running', '')]
      }));

      win.TOXIC.patchBuild({
        builder: { id: 'b1', name: 'b1' }, status: 'fail',
        total_time: '0:00:48', number: 1, uuid: 'bu-b1',
        buildset: { id: 'bs1', builds: [] }
      });

      expect(cells()[0].querySelector('.cancel')).toBeNull();
      expect(row().querySelector('.wf-meta .cancel')).toBeNull();
    });

    it('draws the cancel when a build starts again', function () {
      win.TOXIC.addBuildset(buildset());

      win.TOXIC.patchBuild({
        builder: { id: 'b1', name: 'b1' }, status: 'running',
        total_time: '', number: 1, uuid: 'bu-b1',
        buildset: { id: 'bs1', builds: [] }
      });

      var button = cells()[0].querySelector('.cancel');

      expect(button).not.toBeNull();
      expect(button.dataset.url).toBe('/juca/tupi/build/bu-b1/cancel');
    });
  });
});
