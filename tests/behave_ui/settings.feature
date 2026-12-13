Feature: A user configures one repository.

  # The scenarios run in order, as every feature of this suite does. The
  # repository added in the scenario of the form is the one the last
  # scenario deletes.

  Scenario: The settings of the repository open from the summary
    Given the user is logged in the web interface
    When they open the summary of the repository
    And they click in the settings button of the page
    Then they see the settings of the repository

  Scenario: The advanced card is closed until it is opened
    Given the user is logged in the web interface
    When they open the settings of the repository
    Then the advanced card is closed
    When they open the advanced card
    Then they see the branches of the repository

  Scenario: A branch added to the repository shows up without a reload
    Given the user is logged in the web interface
    When they open the settings of the repository
    And they open the advanced card
    And they add the branch "release"
    Then the branch "release" shows up in the list
    And the page is the same document

  Scenario: A branch removed from the repository goes away without a reload
    Given the user is logged in the web interface
    When they open the settings of the repository
    And they open the advanced card
    And they remove the branch "master"
    Then the branch "master" goes away from the list
    And the page is the same document

  Scenario: An environment variable added shows up in the list
    Given the user is logged in the web interface
    When they open the settings of the repository
    And they open the advanced card
    And they add the environment variable "TOXIC_FLAG" with "1"
    Then they see the environment variable "TOXIC_FLAG" with "1"
    And the page is the same document

  Scenario: The enabled switch saves on its own
    Given the user is logged in the web interface
    When they open the settings of the repository
    And they turn the repository off
    Then the head says the repository is disabled
    When they reload the page
    Then the head says the repository is disabled
    When they turn the repository on
    Then the head does not say the repository is disabled

  Scenario: The name of a new repository is checked while the reader types
    Given the user is logged in the web interface
    When they click in the add repository button of the page
    And they fill the new repository with the name "repo-bla"
    Then they see the name is not available
    When they fill the new repository with the name "repo-free"
    Then they see the name is available

  Scenario: A repository added from the form is cloned
    Given the user is logged in the web interface
    When they click in the add repository button of the page
    And they fill the new repository with the name "repo-added"
    And they fill the clone url of the test repository
    And they submit the form of the new repository
    Then they see the settings of the new repository
    When they open the waterfall of the new repository
    Then they see the buildsets of the new repository

  Scenario: The repository is deleted from the danger zone
    Given the user is logged in the web interface
    When they go back to the list of repositories
    Then they see the card of the new repository
    When they open the settings of the new repository
    And they open the danger zone
    And they confirm the deletion
    Then they are back in the list of repositories
    And the card of the new repository is not there
