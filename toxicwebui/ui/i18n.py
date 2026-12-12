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

The catalogues mark a foreign word with ``<i>``, because the Tornado UI renders
the msgstr as html. Most of the places that show a translation here are text:
the title of the tab, an attribute, the value of the json the scripts read. So
``translate`` returns plain text and ``translate_html`` is what keeps the tag,
for the few places where the translation lands in a flow of html.
"""

import csv
import re

from markupsafe import Markup, escape

from pathlib import Path

LOCALE_COOKIE = 'ui_locale'
DEFAULT_LOCALE = 'en_US'
CATALOG_DIR = Path(__file__).resolve().parents[1] / 'translations' / 'web'

LOCALES = (('en_US', 'English'), ('pt_BR', 'Português'))

_CODES = tuple(code for code, _ in LOCALES)

_catalogs = {}

# the only markup the catalogues carry is the tag of a foreign word, and it
# is what a text context has to lose
_TAGS = re.compile(r'<[^>]+>')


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


def _msgstr(msgid, locale, marker=None):
    """Returns the catalog entry, or the msgid, with ``|`` as a comma."""

    catalog = get_catalog(locale)
    if marker:
        text = catalog.get((msgid, marker), catalog.get(msgid, msgid))
    else:
        text = catalog.get(msgid, msgid)

    return text.replace('|', ',')


def translate(msgid, locale=DEFAULT_LOCALE, **values):
    """Returns ``msgid`` in ``locale`` as plain text.

    The tag of a foreign word is removed: this is the value of an attribute,
    a title of the tab or a string the scripts read, and none of them can
    render it. A page that shows the translation as html asks
    :func:`translate_html` for it.

    A value is interpolated as it is and not escaped here: the result is a
    plain string, so the autoescape of the template escapes the whole thing
    once.
    """

    text = _TAGS.sub('', _msgstr(msgid, locale))

    if values:
        text = text % values

    return text


def translate_html(msgid, locale=DEFAULT_LOCALE, **values):
    """Returns ``msgid`` in ``locale`` as html, the tag of the word included.

    A value is data, so it is escaped here: the msgid may carry markup and the
    result is trusted as it is, and an error detail built from a url or a name
    would otherwise be the one way html reaches the page unescaped.
    """

    text = _msgstr(msgid, locale)

    if values:
        text = text % {key: escape(value) for key, value in values.items()}

    return Markup(text)


def ngettext(singular, plural, count, locale=DEFAULT_LOCALE):
    """Returns the singular or the plural form for ``count``, as text."""

    if count == 1:
        msgid, marker = singular, 'singular'
    else:
        msgid, marker = plural, 'plural'

    return _TAGS.sub('', _msgstr(msgid, locale, marker)) % {'num': count}


class Translator:

    """Binds the lookups to one locale.

    Calling it returns text, ``html`` returns markup and ``ngettext``
    returns the form for a count.
    """

    def __init__(self, locale=DEFAULT_LOCALE):
        self.locale = locale

    def __call__(self, msgid, **values):
        return translate(msgid, self.locale, **values)

    def html(self, msgid, **values):
        return translate_html(msgid, self.locale, **values)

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
