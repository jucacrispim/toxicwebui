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

import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from markupsafe import Markup

from toxicwebui.ui import i18n


def make_request(**cookies):
    return SimpleNamespace(cookies=cookies)


class TranslateTest(TestCase):

    def test_default_locale_returns_the_msgid(self):
        self.assertEqual('Sign in', i18n.translate('Sign in'))

    def test_known_msgid(self):
        self.assertEqual('Entrar', i18n.translate('Sign in', 'pt_BR'))

    def test_unknown_msgid(self):
        self.assertEqual('not in the catalog',
                         i18n.translate('not in the catalog', 'pt_BR'))

    def test_pipe_becomes_comma(self):
        msgid = 'Here you can configure language| date format and theme used.'

        returned = i18n.translate(msgid, 'pt_BR')

        self.assertIn('idioma, o formato', returned)
        self.assertNotIn('|', returned)

    def test_values_are_interpolated(self):
        # no catalogue entry for the singular, so the msgid comes back
        returned = i18n.translate('%(num)s minutes ago', 'pt_BR', num=2)

        self.assertEqual('2 minutes ago', returned)

    def test_the_tag_of_a_foreign_word_is_removed(self):
        # the translation of this msgid marks the foreign word with <i>, and
        # a title of the tab, an attribute or a string the scripts read can
        # not show it
        returned = i18n.translate('Add branch', 'pt_BR')

        self.assertEqual('Adicionar branch', returned)

    def test_nested_tags_are_removed(self):
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, 'xx_XX.csv').write_text(
                'Branches,<i><b>Branches</b></i>\n')

            with patch.object(i18n, 'CATALOG_DIR', Path(tmp)):
                returned = i18n.translate('Branches', 'xx_XX')

        self.assertEqual('Branches', returned)

    def test_the_result_is_not_html(self):
        returned = i18n.translate('Add branch', 'pt_BR')

        self.assertNotIsInstance(returned, Markup)

    def test_a_value_is_escaped(self):
        # a value comes from the data: an error detail with a url or a repo
        # name built by the user would otherwise reach the page as html
        returned = i18n.translate_html('%(num)s minutes ago', 'pt_BR',
                                       num='<script>alert(1)</script>')

        self.assertNotIn('<script>', returned)
        self.assertIn('&lt;script&gt;', returned)

    def test_a_number_is_still_a_number(self):
        self.assertEqual('2 minutes ago',
                         i18n.translate('%(num)s minutes ago', 'pt_BR',
                                        num=2))


class TranslateHtmlTest(TestCase):

    def test_the_tag_of_a_foreign_word_stays(self):
        returned = i18n.translate_html('Add branch', 'pt_BR')

        self.assertIn('<i>branch</i>', returned)
        self.assertIsInstance(returned, Markup)

    def test_a_value_is_not_escaped_by_translate(self):
        # the plain result is a string, so the autoescape of the template
        # escapes the whole thing once. Escaping here would double it
        returned = i18n.translate('%(num)s minutes ago', 'pt_BR',
                                  num='a & b')

        self.assertEqual('a & b minutes ago', returned)

    def test_unknown_msgid(self):
        self.assertEqual('not in the catalog',
                         i18n.translate_html('not in the catalog', 'pt_BR'))

    def test_pipe_becomes_comma(self):
        msgid = 'Here you can configure language| date format and theme used.'

        self.assertNotIn('|', i18n.translate_html(msgid, 'pt_BR'))


class NgettextTest(TestCase):

    def test_singular(self):
        returned = i18n.ngettext('%(num)s minute ago', '%(num)s minutes ago',
                                 1, 'pt_BR')

        self.assertEqual('há 1 minuto', returned)

    def test_plural(self):
        returned = i18n.ngettext('%(num)s minute ago', '%(num)s minutes ago',
                                 5, 'pt_BR')

        self.assertEqual('há 5 minutos', returned)

    def test_default_locale(self):
        returned = i18n.ngettext('%(num)s day ago', '%(num)s days ago', 3)

        self.assertEqual('3 days ago', returned)

    def test_same_msgid_for_both_forms(self):
        self.assertEqual('7 habilitados',
                         i18n.ngettext('%(num)s enabled', '%(num)s enabled',
                                       7, 'pt_BR'))
        self.assertEqual('1 habilitado',
                         i18n.ngettext('%(num)s enabled', '%(num)s enabled',
                                       1, 'pt_BR'))


class CatalogTest(TestCase):

    def test_catalog_is_read_once(self):
        first = i18n.get_catalog('pt_BR')
        second = i18n.get_catalog('pt_BR')

        self.assertIs(first, second)

    def test_rows_that_are_not_translations(self):
        # blank lines and rows with more than three columns are ignored
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'xx_XX.csv'
            path.write_text('\nName,Nome\ntoo,many,columns,here\n'
                            'Add branch,Adicionar <i>branch</i>,singular\n')

            with patch.object(i18n, 'CATALOG_DIR', Path(tmp)):
                catalog = i18n._read('xx_XX')

        self.assertEqual({'Name': 'Nome',
                          ('Add branch', 'singular'):
                          'Adicionar <i>branch</i>'}, catalog)

    def test_locale_without_a_file(self):
        self.assertEqual({}, i18n.get_catalog('en_US'))

    def test_marker_entries(self):
        catalog = i18n.get_catalog('pt_BR')

        self.assertEqual('há %(num)s minuto',
                         catalog[('%(num)s minute ago', 'singular')])
        self.assertEqual('há %(num)s minutos',
                         catalog[('%(num)s minutes ago', 'plural')])

    def test_available_locales(self):
        codes = [code for code, _ in i18n.available_locales()]

        self.assertEqual(['en_US', 'pt_BR'], codes)


class TranslatorTest(TestCase):

    def test_call(self):
        t = i18n.translator('pt_BR')

        self.assertEqual('Entrar', t('Sign in'))

    def test_html(self):
        # the place that shows the translation inside html asks for it
        t = i18n.translator('pt_BR')

        self.assertEqual('Build', t('Build'))
        self.assertEqual('<i>Build</i>', t.html('Build'))

    def test_ngettext(self):
        t = i18n.translator('pt_BR')

        self.assertEqual('há 2 horas',
                         t.ngettext('%(num)s hour ago',
                                    '%(num)s hours ago', 2))

    def test_default_translator(self):
        self.assertEqual('en_US', i18n.DEFAULT_TRANSLATOR.locale)
        self.assertEqual('Sign in', i18n.DEFAULT_TRANSLATOR('Sign in'))


class GetLocaleTest(TestCase):

    def test_no_cookie(self):
        self.assertEqual('en_US', i18n.get_locale(make_request()))

    def test_known_cookie(self):
        self.assertEqual('pt_BR',
                         i18n.get_locale(make_request(ui_locale='pt_BR')))

    def test_unknown_cookie(self):
        self.assertEqual('en_US',
                         i18n.get_locale(make_request(ui_locale='xx_XX')))


class HtmlLangTest(TestCase):

    def test_pt_br(self):
        self.assertEqual('pt-BR', i18n.html_lang('pt_BR'))

    def test_en_us(self):
        self.assertEqual('en-US', i18n.html_lang('en_US'))
