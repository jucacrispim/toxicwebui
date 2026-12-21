Feature: A user opens the page of one step.

  Scenario: The user opens the page of a step from the waterfall
    Given the user is logged in the web interface
    And the repository has a buildset
    And the builds of the buildset are finished
    When they open the page of a step from the waterfall
    Then they see the page of that step
    And the terminal of the step fills the rest of the page

  Scenario: The page of the step goes back to the build
    Given the user is logged in the web interface
    And the repository has a buildset
    And the builds of the buildset are finished
    When they open the page of a step from the waterfall
    And they click in the build of the step page
    Then they see the card of the build
