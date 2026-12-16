/* The settings of a repository, saved without reloading the page.
 *
 * Every form of that page is a form of its own and works on its own: this
 * script only sends the same body to the same url and paints what the
 * server answers. A route answers json when the caller asks for it, so a
 * form without javascript still posts and still gets the page back.
 *
 * One delegated listener for the whole document, like actions.js. The
 * script is loaded by every page and stays out of the way: a submit that
 * does not come from a [data-remote] form is left to the browser.
 */

(function () {
  'use strict';

  var TOXIC = window.TOXIC;
  var tr = function (key, fallback) { return TOXIC.tr(key, fallback); };

  function base() {
    var node = document.querySelector('[data-settings-url]');
    return node ? node.dataset.settingsUrl : '';
  }

  function text(value) {
    return document.createTextNode(value);
  }

  function form(className, url, kind) {
    var node = TOXIC.el('form', className);
    node.method = 'post';
    node.setAttribute('action', url);
    node.dataset.remote = kind;
    return node;
  }

  function hidden(name, value) {
    var input = document.createElement('input');
    input.type = 'hidden';
    input.name = name;
    input.value = value;
    return input;
  }

  function plain(name, value, label) {
    var input = TOXIC.el('input', 'input');
    input.type = 'text';
    if (name) { input.name = name; }
    input.value = value;
    input.readOnly = true;
    if (label) { input.setAttribute('aria-label', label); }
    return input;
  }

  function keyField(value, label) {
    var input = plain('key', value, label);
    input.classList.add('key');
    input.spellcheck = false;
    return input;
  }

  function removeButton(label) {
    var button = TOXIC.el('button', 'x-btn');
    button.type = 'submit';
    button.setAttribute('aria-label', label);
    button.appendChild(TOXIC.icon('x'));
    return button;
  }

  function findBy(nodes, key, value) {
    return Array.prototype.find.call(nodes, function (node) {
      return node.dataset[key] === value;
    });
  }

  function dropPlaceholder(list) {
    var node = list.querySelector('[data-empty-node]');
    if (node) { node.remove(); }
  }

  function addPlaceholder(list) {
    if (list.querySelector('[data-branch]') ||
        list.querySelector('[data-empty-node]')) {
      return;
    }
    var node = TOXIC.el('li', 'chip chip-add', list.dataset.empty || '');
    node.dataset.emptyNode = '';
    list.appendChild(node);
  }

  function branchChip(branch) {
    var chip = TOXIC.el('li', 'chip');
    chip.dataset.branch = branch.name;
    if (branch.only_latest) {
      chip.title = tr('onlyLatest', 'Only most recent changes');
    }
    chip.appendChild(text(branch.name));

    var node = form(null, base() + '/branches/remove', 'branch-remove');
    node.appendChild(hidden('branch', branch.name));
    node.appendChild(removeButton(
      tr('removeBranch', 'Remove branch') + ': ' + branch.name));
    chip.appendChild(node);
    return chip;
  }

  function envvarRow(data) {
    var node = form('kv-row', base() + '/envvars/remove', 'envvar-remove');
    node.dataset.envvar = data.key;
    node.appendChild(keyField(data.key, tr('variableName', 'Variable name')));
    node.appendChild(plain(null, data.value,
                           tr('variableValue', 'Variable value')));
    node.appendChild(removeButton(
      tr('removeVariable', 'Remove variable') + ': ' + data.key));
    return node;
  }

  function secretRow(data) {
    var node = form('kv-row', base() + '/secrets/remove', 'secret-remove');
    node.dataset.secret = data.key;
    node.appendChild(keyField(data.key, tr('secretName', 'Secret name')));

    var mask = TOXIC.el('span', 'secret-mask',
                        '\u2022\u2022\u2022\u2022\u2022\u2022\u2022\u2022');
    mask.setAttribute('aria-hidden', 'true');
    node.appendChild(mask);

    node.appendChild(removeButton(
      tr('removeSecret', 'Remove secret') + ': ' + data.key));
    return node;
  }

  // the secrets come from a service of their own, and the card that holds
  // them starts closed: the list is fetched on the first open, not with
  // the page
  function loadSecrets(list) {
    if (!list || !list.dataset.secretsUrl || list.dataset.secretsLoaded) {
      return;
    }
    list.dataset.secretsLoaded = '1';

    fetch(list.dataset.secretsUrl, {
      credentials: 'same-origin',
      headers: { 'Accept': 'application/json' }
    }).then(function (res) {
      if (res.status === 401) {
        location.href = '/login';
        return null;
      }
      if (!res.ok) { throw new Error(tr('saveError', 'Could not save')); }
      return res.json();
    }).then(function (data) {
      if (!data) { return; }
      (data.secrets || []).forEach(function (secret) {
        // a secret added during this visit is already in the list
        var rows = list.querySelectorAll('[data-secret]');
        if (findBy(rows, 'secret', secret.key)) { return; }
        list.appendChild(secretRow(secret));
      });
    }).catch(function () {
      // the card still shows the row that adds a secret, and the mark goes
      // away so the next open tries the list again
      delete list.dataset.secretsLoaded;
    });
  }

  function paintSlave(data) {
    var list = document.getElementById('slaves-list');
    var row = list && findBy(list.querySelectorAll('[data-slave]'),
                             'slave', data.name);
    if (!row) { return; }

    var node = row.querySelector('form');
    // the attribute and not the property: .action resolves to an absolute
    // url, and the row keeps the path the template wrote
    var path = node.getAttribute('action').replace(/\/(add|remove)$/, '');
    var on = Boolean(data.on);
    node.setAttribute('action', path + (on ? '/remove' : '/add'));
    node.dataset.remote = on ? 'slave-remove' : 'slave-add';

    var button = node.querySelector('button');
    button.replaceChildren(
      TOXIC.icon(on ? 'x' : 'plus'),
      text(' ' + tr(on ? 'remove' : 'add', on ? 'Remove' : 'Add')));
  }

  function paintLead(url) {
    // the head is the only place the page shows the url, and the server
    // just saved it: the answer is the value, not the box it came from
    var mono = document.querySelector('.page-head .mono');
    if (mono && url) { mono.textContent = url; }
  }

  function apply(kind, node, data) {
    if (kind === 'enabled') {
      // the head is the only other place that says the state, and the box
      // itself is already what the reader clicked
      var label = document.querySelector('[data-disabled-label]');
      if (label) { label.hidden = Boolean(data.enabled); }
      return;
    }

    if (kind === 'general') {
      paintLead(data.url);
      TOXIC.toast(tr('saved', 'Saved'), 'success');
      return;
    }

    if (kind === 'parallel') {
      TOXIC.toast(tr('saved', 'Saved'), 'success');
      return;
    }

    if (kind === 'delete') {
      TOXIC.leave();
      location.href = data.url;
      return;
    }

    if (kind === 'branch-add') {
      var branches = document.getElementById('branches-list');
      dropPlaceholder(branches);
      branches.appendChild(branchChip(data.branch));
      node.reset();
      return;
    }

    if (kind === 'branch-remove') {
      var chips = document.getElementById('branches-list');
      var chip = findBy(chips.querySelectorAll('[data-branch]'), 'branch',
                        data.branch);
      if (chip) { chip.remove(); }
      addPlaceholder(chips);
      return;
    }

    if (kind === 'slave-add' || kind === 'slave-remove') {
      paintSlave(data.slave);
      return;
    }

    if (kind === 'envvar-add') {
      document.getElementById('envvars-list').appendChild(envvarRow(data));
      node.reset();
      return;
    }

    if (kind === 'envvar-remove') {
      var envvars = document.getElementById('envvars-list');
      var row = findBy(envvars.querySelectorAll('[data-envvar]'), 'envvar',
                       data.key);
      if (row) { row.remove(); }
      return;
    }

    if (kind === 'secret-add') {
      document.getElementById('secrets-list').appendChild(secretRow(data));
      node.reset();
      return;
    }

    if (kind === 'secret-remove') {
      var secrets = document.getElementById('secrets-list');
      var secret = findBy(secrets.querySelectorAll('[data-secret]'), 'secret',
                          data.key);
      if (secret) { secret.remove(); }
    }
  }

  function busy(button, on) {
    if (!button) { return; }
    button.disabled = on;
    button.classList.toggle('is-busy', on);
  }

  function post(url, body, kind, node, button, onError) {
    busy(button, true);

    fetch(url, {
      method: 'POST',
      credentials: 'same-origin',
      headers: { 'Accept': 'application/json' },
      body: body
    }).then(function (res) {
      // the session expired, and a 303 to the login page would parse as a
      // success and paint nothing
      if (res.status === 401) {
        location.href = '/login';
        return null;
      }
      return res.json().catch(function () { return {}; }).then(
        function (data) {
          if (!res.ok) {
            throw new Error(data.error || tr('saveError', 'Could not save'));
          }
          apply(kind, node, data);
        });
    }).catch(function (err) {
      if (onError) { onError(); }
      TOXIC.toast(err.message || tr('saveError', 'Could not save'), 'fail');
    }).then(function () {
      busy(button, false);
    });
  }

  function submit(node) {
    // the attribute and not the property: .action resolves against the
    // document, so fetch would get an absolute url here
    post(node.getAttribute('action'),
         new URLSearchParams(new FormData(node)),
         node.dataset.remote, node,
         node.querySelector('button[type=submit]'));
  }

  document.addEventListener('submit', function (ev) {
    var node = ev.target;
    if (!node.matches || !node.matches('form[data-remote]')) { return; }
    // the page is the one that carries the base url of the rows. The
    // notifications page has forms of its own with the same data-remote,
    // and its script is the one that must post them
    if (!node.closest('[data-settings-url]')) { return; }
    ev.preventDefault();
    submit(node);
  });

  // the switch of the general card saves the moment it changes. It is a
  // checkbox in a form, and a submit is what a button does: without this
  // listener the box moves and nothing leaves the page
  document.addEventListener('change', function (ev) {
    var box = ev.target;
    if (!box || box.name !== 'enabled' || box.type !== 'checkbox') { return; }

    var node = box.form;
    if (!node || !node.matches('form[data-remote]')) { return; }
    if (!node.closest('[data-settings-url]')) { return; }

    var body = new URLSearchParams();
    if (box.checked) { body.set('enabled', 'on'); }

    post(node.getAttribute('action') + '/enabled', body, 'enabled', node,
         null, function () {
           // the box goes back, otherwise the page says one thing and the
           // repository another
           box.checked = !box.checked;
         });
  });

  // toggle does not bubble, so this listener captures it. An open card is
  // what asks for the secrets
  document.addEventListener('toggle', function (ev) {
    var card = ev.target;
    if (!card.matches || !card.matches('details[open]')) { return; }
    if (!card.closest('[data-settings-url]')) { return; }
    loadSecrets(card.querySelector('#secrets-list'));
  }, true);

  // the card that came open from the server, which is the case of an error
  Array.prototype.forEach.call(
    document.querySelectorAll('[data-settings-url] #secrets-list'),
    function (list) {
      var card = list.closest('details');
      if (card && card.open) { loadSecrets(list); }
    });
})();
