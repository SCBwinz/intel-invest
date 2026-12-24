#!/usr/bin/env bash
# Copies a folder to previews/<run id>/ on the previews branch, which never mixes with main. Keeps the ten newest.
set -euo pipefail
src="$1"
git config user.name "github-actions[bot]"
git config user.email "41898282+github-actions[bot]@users.noreply.github.com"
if git ls-remote --exit-code --heads origin previews >/dev/null; then
  git fetch -q origin previews && git checkout -q -f -B previews origin/previews
else
  git checkout -q --orphan previews && git rm -rqf . && git clean -fdxq
fi
dir="previews/$GITHUB_RUN_ID"
rm -rf "$dir" && mkdir -p "$dir" && cp -r "$src"/. "$dir/"
ls -1d previews/*/ 2>/dev/null | sort -t/ -k2 -n | head -n -10 | xargs -r rm -rf
printf '# Draft Reels\n\nEach folder is one Make Reel run. A draft made while this repository is public is locked (draft.sealed) and opens only with its reviewer'"'"'s key.\n' > README.md
git add -A previews README.md
git commit -qm "Draft from run $GITHUB_RUN_ID" || { echo "Nothing new to save."; exit 0; }
git push -q origin previews
