# Secrets and variables for each channel repo

Add these in the repo: Settings > Secrets and variables > Actions. Or run `bash scripts/set_secrets.sh ORG/REPO` from your laptop.

## Secrets (hidden)

| Name | Where it comes from | Perpetual Happiness | Real Assets intel | Shop intel | Intel Invest |
| --- | --- | --- | --- | --- | --- |
| GEMINI_API_KEY | aistudio.google.com/apikey, one key per channel | yes | yes | yes | yes |
| CLOUDINARY_CLOUD_NAME | Cloudinary console, API keys page | yes | yes | yes | yes |
| CLOUDINARY_API_KEY | same | yes | yes | yes | yes |
| CLOUDINARY_API_SECRET | same | yes | yes | yes | yes |
| IG_USER_ID | Meta app, API setup with Unified login, the account's number | yes | yes (one per city repo or config) | yes | yes |
| IG_ACCESS_TOKEN | Meta app, Generate token beside the account | yes | yes | yes | yes |
| YT_CLIENT_ID | Google Auth Platform > Clients (shared client) | yes | yes | optional | optional |
| YT_CLIENT_SECRET | same | yes | yes | optional | optional |
| YT_REFRESH_TOKEN | OAuth Playground, signed in as the channel owner | yes | yes | optional | optional |

## Variables (visible)

| Name | Example | Notes |
| --- | --- | --- |
| BRAND_NAME | Perpetual Happiness | Shown on the videos |
| HASHTAGS | #economy #globalmarkets #moneyflow | Optional; replaces the line in `channel.yml` |
| IG_HANDLE | perpetualhappiness | Without the @; the connection check confirms the token reaches this handle |
| YT_PRIVACY | private | Leave unset or private until the first uploads look right, then public |
| AMAZON_TAG | yourtag-21 | Shop intel only |
| ENABLE_PUBLISH | true | Set only after reviewing a draft. Nothing posts without it, and nothing posts by itself with it |
| ENABLE_SCHEDULE | true | A draft at 8 AM India time, Monday to Friday, only while the repository is private |
| ENABLE_YOUTUBE | true | Set only once the YouTube secrets pass the check |

## Android app repo (later)

| Name | What it is |
| --- | --- |
| ANDROID_KEYSTORE_BASE64 | The release signing key file, base64 encoded. Keep the original file backed up offline. |
| ANDROID_KEYSTORE_PASSWORD | Its password |
| ANDROID_KEY_ALIAS | The key's alias |
| ANDROID_KEY_PASSWORD | The key's password |

Never paste any of these into chat, email, code or a document.
