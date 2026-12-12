Feature: A user signs in the web interface.

  Scenario: A visitor without a session opens the waterfall
    Given the user is not logged in
    When they open the waterfall of the repository
    Then they see the sign in page

  Scenario: The user types a wrong password
    Given the user is not logged in
    When they sign in with a wrong password
    Then they see the invalid credentials message

  Scenario: The user signs in
    Given the user is not logged in
    When they sign in with their account
    Then they see the list of repositories

  Scenario: The user signs out
    Given the user is logged in the web interface
    When they sign out
    Then they see the sign in page
