# Contributing

Issues and pull requests are welcome.

- Keep the library dependency-free (standard library only).
- Add a test for every change: `python -m unittest discover -s tests`.
- Never commit credentials, refresh tokens, seller IDs, profile IDs or real customer data, including in tests. Use obvious fakes.
- Fee rates and listing limits change. If you update one, link Amazon's source in the pull request.
