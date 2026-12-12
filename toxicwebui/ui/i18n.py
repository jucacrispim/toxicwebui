# -*- coding: utf-8 -*-

# Copyright 2026 Juca Crispim <juca@poraodojuca.net>

# This file is part of toxicbuild.

# toxicbuild is free software: you can redistribute it and/or modify
# it under the terms of the GNU Affero General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.

# toxicbuild is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU Affero General Public License for more details.

# You should have received a copy of the GNU Affero General Public License
# along with toxicbuild. If not, see <http://www.gnu.org/licenses/>.

"""Translations, read from the catalogues the Tornado UI already uses.

One CSV per locale in ``toxicwebui/translations/web``, ``msgid,msgstr``, and
an optional third column with ``singular`` or ``plural`` for the entries that
take a count. ``en_US`` has no file: the msgid is the text, so the default
locale needs no catalogue.

The comma replaces ``|`` in the msgstr, which is how the catalogues carry a
comma without quoting the field.
"""

import csv

from markupsafe import Markup, escape

from pathlib import Path

LOCALE_COOKIE = 'ui_locale'
DEFAULT_LOCALE = 'en_US'
CATALOG_DIR = Path(__file__).resolve().parents[1] / 'translations' / 'web'

LOCALES = (('en_US', 'English'), ('pt_BR', 'Português'))

_CODES = tuple(code for code, _ in LOCALES)

_catalogs = {}


def available_locales():
    """Returns the ``(code, name)`` pairs the UI can show."""

    return LOCALES


def _read(locale):
    """Returns the catalogue of ``locale``.

    A plain msgid maps to a string. An entry with a count maps to a
    ``(msgid, 'singular'|'plural')`` key, so both forms of the same sentence
    fit in one file.
    """

    path = CATALOG_DIR / '{}.csv'.format(locale)
    if not path.exists():
        return {}

    translations = {}
    with path.open(encoding='utf-8', newline='') as fd:
        for row in csv.reader(fd):
            if len(row) == 2:
                translations[row[0]] = row[1]
            elif len(row) == 3:
                translations[(row[0], row[2].strip())] = row[1]

    return translations


def get_catalog(locale):
    """Returns the catalogue of ``locale``, read once."""

    if locale not in _catalogs:
        _catalogs[locale] = _read(locale)

    return _catalogs[locale]


def _render(text, values):
    # the msgid may carry markup, which is why the result is Markup, but a
    # value is data: an error detail built from a url or a name would
    # otherwise be the one way html reaches the page unescaped
    text = text.replace('|', ',')

    if values:
        text = text % {key: escape(value) for key, value in values.items()}

    return Markup(text)


def translate(msgid, locale=DEFAULT_LOCALE, **values):
    """Returns ``msgid`` in ``locale``, or ``msgid`` when there is no entry."""

    return _render(get_catalog(locale).get(msgid, msgid), values)


def ngettext(singular, plural, count, locale=DEFAULT_LOCALE):
    """Returns the singular or the plural form for ``count``."""

    if count == 1:
        msgid, marker = singular, 'singular'
    else:
        msgid, marker = plural, 'plural'

    catalog = get_catalog(locale)
    msgstr = catalog.get((msgid, marker), catalog.get(msgid, msgid))
    return _render(msgstr, {'num': count})


class Translator:

    """Binds the two lookups to one locale."""

    def __init__(self, locale=DEFAULT_LOCALE):
        self.locale = locale

    def __call__(self, msgid, **values):
        return translate(msgid, self.locale, **values)

    def ngettext(self, singular, plural, count):
        return ngettext(singular, plural, count, self.locale)


DEFAULT_TRANSLATOR = Translator()


def translator(locale=DEFAULT_LOCALE):
    """Returns the translator for ``locale``."""

    return Translator(locale)


def get_locale(request):
    """Returns the locale of the request cookie, or the default one."""

    code = request.cookies.get(LOCALE_COOKIE, DEFAULT_LOCALE)
    if code not in _CODES:
        return DEFAULT_LOCALE

    return code


def html_lang(locale):
    """Returns the value for the ``lang`` attribute of ``<html>``."""

    return locale.replace('_', '-')
