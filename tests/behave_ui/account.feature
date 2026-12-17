Feature: A user configures the interface and the account.

  # The language scenario changes the locale cookie and puts it back: the
  # other features read the labels in English. The password scenarios never
  # change the password of the user the suite creates.

  Scenario: The ui settings open from the management tabs
    Given the user is logged in the web interface
    When they open the management page
    And they click in the ui settings tab
    Then they see the ui settings page

  Scenario: The language of the interface changes
    Given the user is logged in the web interface
    When they open the ui settings page
    And they choose the language "pt_BR"
    And they save the ui settings
    Then the settings page says "Configurações de UI"
    When they choose the language "en_US"
    And they save the ui settings
    Then the settings page says "UI settings"

  Scenario: The theme switch of the ui settings changes the theme
    Given the user is logged in the web interface
    When they open the ui settings page
    And they turn the dark theme switch on
    Then the theme of the page is "dark"
    When they turn the dark theme switch off
    Then the theme of the page is "light"

  Scenario: The user settings open from the tabs and show the account
    Given the user is logged in the web interface
    When they open the ui settings page
    And they click in the user settings tab
    Then they see the account of the user

  Scenario: Changing the password asks for the current one
    Given the user is logged in the web interface
    When they open the user settings page
    And they fill the password change with "not-the-password", "456", "456"
    And they submit the password change
    Then they see the "The current password is wrong." message

  Scenario: The confirmation of the new password is checked
    Given the user is logged in the web interface
    When they open the user settings page
    And they fill the password change with "123", "456", "789"
    And they submit the password change
    Then they see the "The passwords do not match." message
