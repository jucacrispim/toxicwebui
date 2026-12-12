Feature: A user watches one build.

  Scenario: The user opens the page of a build from the waterfall
    Given the user is logged in the web interface
    And the repository has a buildset
    And the builds of the buildset are finished
    When he opens the page of the first build
    Then he sees the card of the build
    And he sees the steps of the build, each with a terminal
    And one of the terminals shows the output of the step

  Scenario: The page tells the status of every step
    Given the user is logged in the web interface
    And the repository has a buildset
    And the builds of the buildset are finished
    When he opens the page of the first build
    Then the status of every step is painted

  Scenario: The follow of the output starts on and can be turned off
    Given the user is logged in the web interface
    And the repository has a buildset
    And the builds of the buildset are finished
    When he opens the page of the first build
    Then the follow of the output is on
    When he clicks in the follow of the output
    Then the follow of the output is off

  Scenario: The user reruns a build and the page follows the new one
    Given the user is logged in the web interface
    And the repository has a buildset
    And the builds of the buildset are finished
    When he opens the page of the first build
    And he clicks in the rerun button of the build
    Then he sees the page of the new build
