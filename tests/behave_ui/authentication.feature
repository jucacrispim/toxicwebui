Feature: A user signs in the web interface.

  Scenario: A visitor without a session opens the waterfall
    Given the user is not logged in
    When he opens the waterfall of the repository
    Then he sees the sign in page

  Scenario: The user types a wrong password
    Given the user is not logged in
    When he signs in with a wrong password
    Then he sees the invalid credentials message

  Scenario: The user signs in
    Given the user is not logged in
    When he signs in with his account
    Then he sees the list of repositories

  Scenario: The user signs out
    Given the user is logged in the web interface
    When he signs out
    Then he sees the sign in page
