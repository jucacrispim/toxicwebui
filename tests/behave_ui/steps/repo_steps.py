# -*- coding: utf-8 -*-
# Steps of the summary of a repository.
#
# The summary is the list of buildsets of one repository. It is reached from
# the card of the home page and from the crumb of any other page of the
# repository, so the two ways in are steps here.
#
# The chip of a build is the only door to the page of a build from this page,
# and it carries the name of the builder: the number of the build is in the
# tooltip. That is why the text of the chip is checked by its shape.

from behave import then, when
from selenium.webdriver.common.by import By

from tests.behave_ui import SeleniumBrowserException, take_screenshot
from tests.behave_ui.steps.base_steps import (  # noqa f401
    find, logged_in_webui, repo_waterfall_url, REPO_URL)
from tests.behave_ui.steps.build_steps import STATUSES  # noqa f401
from tests.behave_ui.steps.repos_steps import CARD

SUMMARY = '.repo-main'
LIST = '.buildset-list'
ROW = '.buildset-row[data-buildset]'
CHIP = '.buildset-builds .build-chip'
HEAD_PILL = '[data-repo-status] .pill'
CARD_NAME = CARD + ' .repo-card-title a'
CRUMB_NAME = '.crumb a[href$="/{}"]'.format(REPO_URL)
RERUN_ROW = '.buildset-row [data-rerun]'

# the builders of testdata/repo/toxicbuild.yml. The chip carries the name of
# the builder, so a chip called ``Build #1`` means the name was lost
BUILDERS = ('builder-1', 'builder-2', 'builder-3')


def summary_url(context):
    return context.ui_url + REPO_URL


def rows(browser):
    return browser.find_elements(By.CSS_SELECTOR, ROW)


def chips(browser):
    return browser.find_elements(By.CSS_SELECTOR, CHIP)


@when('they click in the name of the card')
@take_screenshot
def clicks_the_name_of_the_card(context):
    browser = context.browser
    # the summary is opened from the home page, which is where the cards are
    browser.get(context.ui_url)

    link = browser.wait_element_become_present(find(browser, CARD_NAME),
                                               what=CARD_NAME)
    # the default action of the click is what navigates, so it goes straight
    # to the element and not to the point where it is
    browser.click_js(link)
    browser.wait_element_become_present(find(browser, SUMMARY), what=SUMMARY)


@when('they open the summary of the repository')
@take_screenshot
def opens_the_summary(context):
    context.browser.get(summary_url(context))


@when('they click in the chip of a build')
@take_screenshot
def clicks_the_chip(context):
    browser = context.browser
    chip = browser.wait_element_become_present(find(browser, CHIP),
                                               what=CHIP)

    # the page of that build is the one that has to open, so the uuid of the
    # chip is what tells it from any other build
    context.build_uuid = chip.get_attribute('data-build')
    browser.click_js(chip)


@when('they click in the name of the repository in the crumb')
@take_screenshot
def clicks_the_crumb(context):
    browser = context.browser
    link = browser.wait_element_become_present(find(browser, CRUMB_NAME),
                                               what=CRUMB_NAME)
    browser.click_js(link)
    browser.wait_element_become_present(find(browser, SUMMARY), what=SUMMARY)


@when('they reschedule the buildset from the summary')
@take_screenshot
def reschedules_from_the_summary(context):
    browser = context.browser
    context.rows_before = len(rows(browser))

    button = browser.wait_element_become_present(find(browser, RERUN_ROW),
                                                 what=RERUN_ROW)
    browser.click_js(button)


@then('they see the list of buildsets')
@take_screenshot
def sees_the_list_of_buildsets(context):
    browser = context.browser
    # the poller creates the first buildset a few seconds after the
    # repository exists. The summary has a socket even before that, so this
    # waits across reloads and then lets the stream do its part
    found = browser.refresh_until(lambda: bool(rows(browser)), timeout=60)
    assert found

    for row in rows(browser):
        assert row.get_attribute('data-buildset')
        assert row.find_element(By.CSS_SELECTOR, '.buildset-title a').text


@then('they see the builds of the buildset')
@take_screenshot
def sees_the_builds(context):
    browser = context.browser
    browser.wait_until(lambda: bool(chips(browser)), timeout=60)

    for chip in chips(browser):
        assert chip.get_attribute('data-build')

        title = chip.find_element(By.CSS_SELECTOR, '.build-chip-title').text
        # the name of the builder and not the number of the build
        assert title.strip() in BUILDERS, title

        status = chip.find_element(
            By.CSS_SELECTOR, '.build-chip-status').text
        assert status.strip()


@then('they see the page of the build')
@take_screenshot
def sees_the_page_of_the_build(context):
    browser = context.browser

    try:
        card = browser.wait_element_become_present(
            find(browser, '[data-build-card]'), what='[data-build-card]')
    except SeleniumBrowserException:
        if '/build/' not in browser.current_url:
            raise AssertionError('the chip did not open a build, still at {}'
                                 .format(browser.current_url))
        raise

    # the build that opened is the one of the chip that was clicked
    assert card.get_attribute('data-build') == context.build_uuid


@then('they see the status of the repository in the head')
@take_screenshot
def sees_the_status_in_the_head(context):
    browser = context.browser
    pill = browser.wait_element_become_present(find(browser, HEAD_PILL),
                                               what=HEAD_PILL)
    assert pill.text.strip()

    status = pill.get_attribute('data-status')
    # a status with no colour is a plain pill, and the plain one has no
    # data-status at all
    assert status is None or status in STATUSES


@then('a new row shows up in the summary')
@take_screenshot
def new_row_in_the_summary(context):
    browser = context.browser
    expected = context.rows_before + 1

    browser.wait_until(lambda: len(rows(browser)) >= expected, timeout=60)
