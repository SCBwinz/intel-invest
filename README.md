# Intel Invest

Automated short-video pipeline for Intel Invest, owned by Mr Subhash Burad (SCBwinz).

- `channel.yml`: brand, audience, formats and content rules.
- `SECRETS.md`: the secrets and variables to add under Settings > Secrets and variables > Actions.
- `.github/workflows/check-connections.yml`: run it from the Actions tab after adding secrets; it checks Gemini, Cloudinary, Instagram and YouTube without printing any secret.
- `docs/`: the website for GitHub Pages (home and privacy policy, which Google asks for before the YouTube upload app can leave Testing).
- `scripts/`: `set_secrets.sh` saves secrets from a laptop with the GitHub CLI; `make_pages.py` rebuilds `docs/` if the brand name changes.

Next: add the secrets, run **Check service connections**, then the video pipeline (adapted from AI Lingo) is added here.
