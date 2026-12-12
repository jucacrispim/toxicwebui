Feature: A user watches the buildsets of one repository.

  Scenario: The user opens the summary from the card
    Given the user is logged in the web interface
    And the repository has a buildset
    When he clicks in the name of the card
    Then he sees the list of buildsets
    And he sees the builds of the buildset

  Scenario: The chip of a build leads to the page of that build
    Given the user is logged in the web interface
    And the repository has a buildset
    And the builds of the buildset are finished
    When he opens the summary of the repository
    And he clicks in the chip of a build
    Then he sees the page of the build

  Scenario: The head of the summary tells the status of the repository
    Given the user is logged in the web interface
    And the repository has a buildset
    And the builds of the buildset are finished
    When he opens the summary of the repository
    Then he sees the status of the repository in the head

  Scenario: The crumb of the repository leads back to the summary
    Given the user is logged in the web interface
    And the repository has a buildset
    When he opens the waterfall of the repository
    And he clicks in the name of the repository in the crumb
    Then he sees the list of buildsets

  Scenario: A new buildset shows up in the summary without a reload
    Given the user is logged in the web interface
    And the repository has a buildset
    When he opens the summary of the repository
    And he reschedules the buildset from the summary
    Then a new row shows up in the summary
