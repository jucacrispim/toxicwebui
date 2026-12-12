# -*- coding: utf-8 -*-
# Steps of the list of repositories.

from behave import then, when
from selenium.webdriver.common.by import By

from tests.behave_ui import take_screenshot
from tests.behave_ui.steps.base_steps import find

CARD = '.repo-card[data-name="repo-bla"]'


@then('they see the card of the repository')
@take_screenshot
def sees_card_of_the_repository(context):
    browser = context.browser
    el = browser.wait_element_become_present(find(browser, CARD))
    assert el


@then('they see the status of the repository in the card')
@take_screenshot
def sees_status_in_the_card(context):
    browser = context.browser
    el = browser.wait_element_become_present(
        find(browser, CARD + ' .repo-card-status .pill'))
    assert el


@when('they click in the waterfall link of the card')
@take_screenshot
def clicks_waterfall_link(context):
    browser = context.browser
    link = browser.wait_element_become_present(
        find(browser, CARD + ' .repo-card-foot a[href$="/waterfall"]'))
    browser.click(link)


@when('they filter the list by "{term}"')
@take_screenshot
def filters_the_list(context, term):
    browser = context.browser
    field = browser.wait_element_become_present(
        find(browser, '[data-repo-filter]'))
    field.clear()
    field.send_keys(term)


@then('the card of the repository is hidden')
@take_screenshot
def card_is_hidden(context):
    browser = context.browser

    def fn():
        card = browser.find_elements(By.CSS_SELECTOR, CARD)[0]
        return not card.is_displayed()

    browser.wait_until(fn, timeout=10)


@then('the card of the repository is shown')
@take_screenshot
def card_is_shown(context):
    browser = context.browser

    def fn():
        card = browser.find_elements(By.CSS_SELECTOR, CARD)[0]
        return card.is_displayed()

    browser.wait_until(fn, timeout=10)
