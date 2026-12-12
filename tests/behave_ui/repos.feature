Feature: The list of repositories.

  Scenario: The user sees the repository in the list
    Given the user is logged in the web interface
    Then he sees the card of the repository
    And he sees the status of the repository in the card

  Scenario: The user opens the waterfall from the card
    Given the user is logged in the web interface
    When he clicks in the waterfall link of the card
    Then he sees the builders of the repository

  Scenario: The user filters the list
    Given the user is logged in the web interface
    When he filters the list by "nothing-here"
    Then the card of the repository is hidden
    When he filters the list by "repo"
    Then the card of the repository is shown
