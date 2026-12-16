Feature: A user manages the slaves of the account.

  # The slave added in the middle of the feature is the one the last
  # scenario deletes. The `repo-slave` the other features use comes from
  # environment.py.

  Scenario: The management page opens from the repositories management
    Given the user is logged in the web interface
    When they open the management page
    And they click in the manage slaves tab
    Then they see the row of the slave "repo-slave"

  Scenario: The management page filters the rows
    Given the user is logged in the web interface
    When they open the slaves management page
    And they filter the slaves rows by "nothing-here"
    Then the row of the slave "repo-slave" is hidden
    When they filter the slaves rows by "repo"
    Then the row of the slave "repo-slave" is shown

  Scenario: The name of a new slave is checked while the reader types
    Given the user is logged in the web interface
    When they open the slaves management page
    And they click in the add slave button of the page
    And they fill the new slave with the name "repo-slave"
    Then they see the name is not available
    When they fill the new slave with the name "repo-free"
    Then they see the name is available

  Scenario: A slave added from the form keeps its settings
    Given the user is logged in the web interface
    When they open the slaves management page
    And they click in the add slave button of the page
    And they fill the new slave with the name "web-slave"
    And they fill the host "localhost" of the new slave
    And they fill the port "7777" of the new slave
    And they fill the token "123" of the new slave
    And they submit the form of the new slave
    Then they see the settings of the slave "web-slave"
    When they change the port of the slave to "7778"
    And they reload the settings of the slave
    Then they see the port "7778" of the slave

  Scenario: The slave is deleted from the danger zone
    Given the user is logged in the web interface
    When they open the slaves management page
    Then they see the row of the slave "web-slave"
    When they open the settings of the slave "web-slave"
    And they open the danger zone
    And they confirm the deletion of the slave
    Then they are back in the slaves management page
    And the row of the slave "web-slave" is not there
