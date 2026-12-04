# Security

Please report security problems privately through GitHub's "Report a vulnerability" button on this repository rather than in a public issue.

This library never stores credentials. `LwaCredentials` keeps the client secret and refresh token out of its `repr`, and nothing is logged.
