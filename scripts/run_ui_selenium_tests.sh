#!/bin/sh
# The selenium suite of the new ui.
#
# The steps of this suite look for the markup of the FastAPI templates, so
# it runs apart from tests/behave, which drives the Tornado pages. Both need
# a display, so this wraps behave in Xvfb the same way.

export DISPLAY=:99
Xvfb :99  -ac -screen 0, 1368x768x24 &
ver=`chromedriver --version | cut -d' ' -f 2 | cut -d'.' -f1`
export CHROME_VERSION=$ver
behave tests/behave_ui
status=$?
killall Xvfb
rm -f /tmp/.X99-lock
exit $status
