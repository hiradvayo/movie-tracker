# Contributing

Thanks for helping! Small fixes and big ideas are both welcome.

1. **Open an issue first** for anything large, so we agree on the idea before you spend time on it.
2. Fork, make a branch, and keep each pull request about one thing.
3. Run the tests before you push:
   ```bash
   cd desktop && python -m unittest discover -s tests
   ```
4. For the phone app (`web/`): change `VERSION` in `web/sw.js` whenever any file in `web/` changes, otherwise phones keep the old files.
5. **Never commit personal data or secrets**: movies, posters, API keys, tokens, signing keys. See [docs/SAFETY.md](docs/SAFETY.md).

Code style: clear names, short functions, comments that explain *why*. No new dependencies without a good reason.
