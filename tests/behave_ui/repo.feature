Feature: A user watches the buildsets of one repository.

  Scenario: The user opens the summary from the card
    Given the user is logged in the web interface
    And the repository has a buildset
    When they click in the name of the card
    Then they see the list of buildsets
    And they see the builds of the buildset

  Scenario: The chip of a build leads to the page of that build
    Given the user is logged in the web interface
    And the repository has a buildset
    And the builds of the buildset are finished
    When they open the summary of the repository
    And they click in the chip of a build
    Then they see the page of the build

  Scenario: The head of the summary tells the status of the repository
    Given the user is logged in the web interface
    And the repository has a buildset
    And the builds of the buildset are finished
    When they open the summary of the repository
    Then they see the status of the repository in the head

  Scenario: The crumb of the repository leads back to the summary
    Given the user is logged in the web interface
    And the repository has a buildset
    When they open the waterfall of the repository
    And they click in the name of the repository in the crumb
    Then they see the list of buildsets

  Scenario: A new buildset shows up in the summary without a reload
    Given the user is logged in the web interface
    And the repository has a buildset
    When they open the summary of the repository
    And they reschedule the buildset from the summary
    Then a new row shows up in the summary
