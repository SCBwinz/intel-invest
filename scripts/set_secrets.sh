#!/usr/bin/env bash
# Saves one channel repo's secrets and variables with the GitHub CLI, from your own computer.
# Values are typed (or pasted) at a hidden prompt; nothing is echoed or written to disk.
# Usage: bash scripts/set_secrets.sh ORG/REPO
# Needs: gh (https://cli.github.com), signed in with `gh auth login` as an Owner of the organization.
set -euo pipefail
repo="${1:-}"
if [[ ! "$repo" =~ ^[A-Za-z0-9._-]+/[A-Za-z0-9._-]+$ ]]; then
  echo "Usage: bash scripts/set_secrets.sh ORG/REPO" >&2
  exit 1
fi
command -v gh >/dev/null || { echo "Install the GitHub CLI first: https://cli.github.com" >&2; exit 1; }

secrets=(GEMINI_API_KEY CLOUDINARY_CLOUD_NAME CLOUDINARY_API_KEY CLOUDINARY_API_SECRET
         IG_USER_ID IG_ACCESS_TOKEN YT_CLIENT_ID YT_CLIENT_SECRET YT_REFRESH_TOKEN)
variables=(BRAND_NAME IG_HANDLE YT_PRIVACY AMAZON_TAG)

echo "Saving secrets for $repo. Press Enter on an empty line to skip one."
for name in "${secrets[@]}"; do
  read -r -s -p "$name: " value; echo
  if [[ -n "$value" ]]; then
    printf '%s' "$value" | gh secret set "$name" --repo "$repo"
  fi
  unset value
done
echo "Now the variables (these are not secret)."
for name in "${variables[@]}"; do
  read -r -p "$name: " value
  if [[ -n "$value" ]]; then
    gh variable set "$name" --repo "$repo" --body "$value"
  fi
done
echo "Done. Run 'Check service connections' in the repo's Actions tab."
