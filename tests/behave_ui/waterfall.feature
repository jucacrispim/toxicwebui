Feature: A user watches the builds in the waterfall.

  Scenario: The user sees the buildsets of the repository
    Given the user is logged in the web interface
    And the repository has a buildset
    Then he sees the builders of the repository
    And he sees the blocks of a build

  Scenario: The user reschedules a buildset
    Given the user is logged in the web interface
    And the repository has a buildset
    When he clicks in the rerun button of the buildset
    Then he sees the "Buildset re-scheduled" message

  Scenario: A new buildset arrives without a reload
    Given the user is logged in the web interface
    And the repository has a buildset
    When he reschedules the builds
    Then a new row shows up without a reload

  Scenario: The builds finish without a reload
    Given the user is logged in the web interface
    And the repository has a buildset
    When he reschedules the builds
    And the builds start running
    Then the rows stop showing a running build
