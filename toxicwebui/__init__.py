# -*- coding: utf-8 -*-

import gettext
import os
from toxiccore.conf import Settings

# pylint: disable=global-statement

here = os.path.dirname(os.path.abspath(__file__))

# translations for cli
cli_translations = os.path.join(here, 'translations')
gettext.install('toxicwebui', cli_translations)
t = gettext.translation('toxicwebui', cli_translations, fallback=True)
translate = t.gettext


__version__ = '0.14.0'


ENVVAR = 'TOXICWEBUI_SETTINGS'
DEFAULT_SETTINGS = 'toxicwebui.conf'

settings = None


def create_settings():
    global settings

    settings = Settings(ENVVAR, DEFAULT_SETTINGS)
