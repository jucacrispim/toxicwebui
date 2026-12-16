Feature: A user configures the notifications of one repository.

  # The scenarios run in order, as every feature of this suite does. The
  # Slack notification enabled in the middle is disabled at the end, so the
  # repository the next feature gets has no notification.

  Scenario: The notifications open from the settings tab
    Given the user is logged in the web interface
    When they open the settings of the repository
    And they click in the notifications tab
    Then they see the notifications of the repository

  Scenario: A notification is not saved while a required field is empty
    Given the user is logged in the web interface
    When they open the notifications of the repository
    Then the save of the Slack notification is disabled
    When they fill the Slack webhook with "https://hooks.slack.test/x"
    Then the save of the Slack notification is enabled

  Scenario: A notification enabled stays enabled after a reload
    Given the user is logged in the web interface
    When they open the notifications of the repository
    And they fill the Slack webhook with "https://hooks.slack.test/x"
    And they fill the Slack branches with "master"
    And they mark the status "fail" in the Slack notification
    And they enable the Slack notification
    Then the Slack notification is enabled
    And the Slack notification says "1 branch · 1 status"
    And the page is the same document
    When they reload the notifications of the repository
    Then the Slack notification keeps the webhook "https://hooks.slack.test/x"
    And the Slack notification keeps the branch "master"
    And the Slack notification keeps the status "fail"

  Scenario: A notification disabled goes back to disabled
    Given the user is logged in the web interface
    When they open the notifications of the repository
    And they disable the Slack notification
    Then the Slack notification is disabled
    And the page is the same document
    When they reload the notifications of the repository
    Then the Slack notification is disabled
