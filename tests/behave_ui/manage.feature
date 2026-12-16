Feature: A user manages the repositories of the account.

  # The repository is the one environment.py creates for every feature, and
  # the switch scenario turns it off and back on: the next feature expects
  # it enabled.

  Scenario: The management page opens from the list of repositories
    Given the user is logged in the web interface
    When they click in the manage button of the page
    Then they see the row of the repository

  Scenario: The management page filters the rows
    Given the user is logged in the web interface
    When they open the management page
    And they filter the management rows by "nothing-here"
    Then the row of the repository is hidden
    When they filter the management rows by "repo"
    Then the row of the repository is shown

  Scenario: The import menu closes on a click outside of it
    Given the user is logged in the web interface
    When they open the management page
    And they open the import menu
    Then the import menu is open
    When they click outside the import menu
    Then the import menu is closed

  Scenario: The enabled switch of a row saves without a reload
    Given the user is logged in the web interface
    When they open the management page
    And they turn the repository off in the management page
    Then the row of the repository is marked as disabled
    And the count of enabled repositories is "0"
    And the page is the same document
    When they reload the management page
    Then the row of the repository is marked as disabled
    When they turn the repository on in the management page
    Then the row of the repository is enabled
    And the count of enabled repositories is "1"
