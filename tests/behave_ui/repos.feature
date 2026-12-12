Feature: The list of repositories.

  Scenario: The user sees the repository in the list
    Given the user is logged in the web interface
    Then they see the card of the repository
    And they see the status of the repository in the card

  Scenario: The user opens the waterfall from the card
    Given the user is logged in the web interface
    When they click in the waterfall link of the card
    Then they see the builders of the repository

  Scenario: The user filters the list
    Given the user is logged in the web interface
    When they filter the list by "nothing-here"
    Then the card of the repository is hidden
    When they filter the list by "repo"
    Then the card of the repository is shown
