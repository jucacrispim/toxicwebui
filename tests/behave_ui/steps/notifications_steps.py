# -*- coding: utf-8 -*-
# Steps of the notifications of a repository.
#
# The page saves every plugin with fetch and paints the answer in the same
# document, so a step that must not reload marks the window before the
# click: a navigation throws the mark away.
#
# A plugin is identified by the action of its form, which carries the name
# the notifications server gave it. No selector was added to the template
# only for these steps.

from behave import then, when
from selenium.webdriver.common.by import By

from tests.behave_ui import take_screenshot
from tests.behave_ui.steps.base_steps import REPO_URL, find
from tests.behave_ui.steps.settings_steps import mark

NOTIF_PAGE = 'main[data-notifications-url]'
NOTIF_TAB = 'a.tab[href$="/notifications"]'
CARD_FORM = 'details.notif form[action$="/notifications/{}"]'
SAVE = '[data-notif-save]'
DISABLE = '[data-notif-disable]'
SUB = '.notif-sub'

SLACK = 'slack-notification'
WEBHOOK = '#slack-notification-webhook_url'
BRANCHES = '#slack-notification-branches'
STATUS_BOX = 'input[name="statuses"][value="{}"]'

# the title each plugin shows, in the order the notifications server lists
# them
TITLES = {'slack-notification': 'Slack',
          'email-notification': 'Email',
          'custom-webhook': 'Custom Webhook'}

# the statuses the page offers: only the ones a notification actually gets.
# A buildset without config or without builds is never notified, and
# preparing and pending are statuses of a build and a step
STATUSES = {'running', 'cancelled', 'exception', 'fail', 'warning', 'success'}


def notifications_url(context):
    return context.ui_url + REPO_URL + '/notifications'


def card(browser, name):
    """Returns the details element of the plugin ``name``, open or closed."""

    wanted = CARD_FORM.format(name)
    form = browser.wait_element_become_present(
        find(browser, wanted), check_display=False, what=wanted)
    return form.find_element(By.XPATH, './ancestor::details[1]')


def open_card(browser, name):
    """Returns the card of ``name`` open, clicking the summary if needed."""

    node = card(browser, name)
    if node.get_attribute('open') is None:
        browser.click_js(node.find_element(By.CSS_SELECTOR, 'summary'))

    browser.wait_until(lambda: node.get_attribute('open') is not None,
                       timeout=10)
    return node


def is_on(node):
    return 'is-on' in (node.get_attribute('class') or '')


@when('they click in the notifications tab')
@take_screenshot
def clicks_notifications_tab(context):
    browser = context.browser
    link = browser.wait_element_become_present(find(browser, NOTIF_TAB),
                                               what=NOTIF_TAB)
    browser.click_js(link)
    browser.wait_element_become_present(find(browser, NOTIF_PAGE),
                                        what=NOTIF_PAGE)


@when('they open the notifications of the repository')
@take_screenshot
def opens_notifications(context):
    browser = context.browser
    browser.get(notifications_url(context))
    browser.wait_element_become_present(find(browser, NOTIF_PAGE),
                                        what=NOTIF_PAGE)


@then('they see the notifications of the repository')
@take_screenshot
def sees_notifications(context):
    browser = context.browser

    for name, title in TITLES.items():
        node = card(browser, name)
        found = node.find_element(By.CSS_SELECTOR, '.notif-title')
        assert found.text.strip() == title
        # the repository starts with no notification configured
        assert not is_on(node)
        assert node.find_element(By.CSS_SELECTOR, SUB).text.strip() \
            == 'not configured'

    # the statuses the page offers are the ones a notification gets
    slack = card(browser, SLACK)
    values = {box.get_attribute('value') for box in slack.find_elements(
        By.CSS_SELECTOR, 'input[name="statuses"]')}
    assert values == STATUSES, values

    # the tab of the page is the one marked
    active = browser.find_element(By.CSS_SELECTOR, 'a.tab.is-active')
    assert active.get_attribute('href').endswith('/notifications')


@then('the save of the Slack notification is disabled')
@take_screenshot
def save_is_disabled(context):
    browser = context.browser
    node = open_card(browser, SLACK)
    button = node.find_element(By.CSS_SELECTOR, SAVE)

    assert button.get_attribute('disabled') is not None


@then('the save of the Slack notification is enabled')
@take_screenshot
def save_is_enabled(context):
    browser = context.browser
    node = card(browser, SLACK)
    button = node.find_element(By.CSS_SELECTOR, SAVE)

    browser.wait_until(lambda: button.is_enabled(), timeout=10)


@when('they fill the Slack webhook with "{url}"')
@take_screenshot
def fills_the_webhook(context, url):
    browser = context.browser
    node = open_card(browser, SLACK)
    field = browser.wait_element_become_present(
        lambda: node.find_element(By.CSS_SELECTOR, WEBHOOK), what=WEBHOOK)

    field.clear()
    field.send_keys(url)
    assert field.get_attribute('value') == url


@when('they fill the Slack branches with "{branches}"')
@take_screenshot
def fills_the_branches(context, branches):
    browser = context.browser
    node = open_card(browser, SLACK)
    field = browser.wait_element_become_present(
        lambda: node.find_element(By.CSS_SELECTOR, BRANCHES),
        what=BRANCHES)

    field.clear()
    field.send_keys(branches)
    assert field.get_attribute('value') == branches


@when('they mark the status "{status}" in the Slack notification')
@take_screenshot
def marks_the_status(context, status):
    browser = context.browser
    node = open_card(browser, SLACK)
    css = STATUS_BOX.format(status)
    box = browser.wait_element_become_present(
        lambda: node.find_element(By.CSS_SELECTOR, css),
        check_display=False, what=css)

    # the checkbox is a hidden input behind the pill, so the click goes to
    # the label that draws it
    pill = box.find_element(By.XPATH, './ancestor::label[1]')
    browser.click_js(pill)
    browser.wait_until(lambda: box.is_selected(), timeout=10)


@when('they enable the Slack notification')
@take_screenshot
def enables_slack(context):
    browser = context.browser
    node = open_card(browser, SLACK)
    mark(browser)
    browser.click_js(node.find_element(By.CSS_SELECTOR, SAVE))


@then('the Slack notification is enabled')
@take_screenshot
def slack_is_enabled(context):
    browser = context.browser
    node = open_card(browser, SLACK)

    browser.wait_until(lambda: is_on(node), timeout=30)
    assert node.find_element(By.CSS_SELECTOR, '[data-notif-on]').is_displayed()
    assert not node.find_element(By.CSS_SELECTOR,
                                 '[data-notif-off]').is_displayed()
    assert node.find_element(By.CSS_SELECTOR, DISABLE).is_displayed()


@then('the Slack notification says "{sub}"')
@take_screenshot
def slack_says(context, sub):
    browser = context.browser
    node = open_card(browser, SLACK)

    assert node.find_element(By.CSS_SELECTOR, SUB).text.strip() == sub


@when('they reload the notifications of the repository')
@take_screenshot
def reloads_notifications(context):
    browser = context.browser
    browser.refresh()
    browser.wait_element_become_present(find(browser, NOTIF_PAGE),
                                        what=NOTIF_PAGE)


@then('the Slack notification keeps the webhook "{url}"')
@take_screenshot
def keeps_the_webhook(context, url):
    browser = context.browser
    node = open_card(browser, SLACK)
    field = node.find_element(By.CSS_SELECTOR, WEBHOOK)

    assert field.get_attribute('value') == url


@then('the Slack notification keeps the branch "{branch}"')
@take_screenshot
def keeps_the_branch(context, branch):
    browser = context.browser
    node = open_card(browser, SLACK)
    field = node.find_element(By.CSS_SELECTOR, BRANCHES)

    assert branch in field.get_attribute('value')


@then('the Slack notification keeps the status "{status}"')
@take_screenshot
def keeps_the_status(context, status):
    browser = context.browser
    node = open_card(browser, SLACK)
    box = node.find_element(By.CSS_SELECTOR, STATUS_BOX.format(status))

    assert box.is_selected()


@when('they disable the Slack notification')
@take_screenshot
def disables_slack(context):
    browser = context.browser
    node = card(browser, SLACK)
    button = browser.wait_element_become_present(
        lambda: node.find_element(By.CSS_SELECTOR, DISABLE), what=DISABLE)

    mark(browser)
    browser.click_js(button)


@then('the Slack notification is disabled')
@take_screenshot
def slack_is_disabled(context):
    browser = context.browser
    node = open_card(browser, SLACK)

    browser.wait_until(lambda: not is_on(node), timeout=30)
    assert node.find_element(By.CSS_SELECTOR,
                             '[data-notif-off]').is_displayed()
    assert not node.find_element(By.CSS_SELECTOR,
                                 '[data-notif-on]').is_displayed()
    assert not node.find_element(By.CSS_SELECTOR, DISABLE).is_displayed()
    assert node.find_element(By.CSS_SELECTOR, '[data-notif-label]') \
        .text.strip() == 'Enable'
    assert node.find_element(By.CSS_SELECTOR, SUB).text.strip() \
        == 'not configured'
