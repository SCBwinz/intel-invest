"""Asks Meta, by reading only, why it refuses this channel's token: its own words, the app the token belongs to, and the token's
state. The answer goes to a file that the workflow locks, because the run pages of a public repository are public. The token is
never written, and it is taken out of Meta's answers in case one repeats it."""
import base64, json, os, urllib.error, urllib.parse, urllib.request
from datetime import datetime, timezone

account, token = os.environ.get('ACCOUNT_ID', '').strip(), os.environ.get('ACCESS_TOKEN', '').strip()
version = os.environ.get('API_VERSION') or 'v27.0'


def get(path, host='graph.facebook.com', **params):
    r = urllib.request.Request(f'https://{host}/{version}/{path}?' + urllib.parse.urlencode(params), headers={'Authorization': 'Bearer ' + token})
    try:
        with urllib.request.urlopen(r, timeout=20) as a: return json.load(a)
    except urllib.error.HTTPError as e:
        try: return {'http': e.code, **json.load(e)}
        except Exception: return {'http': e.code}
    except Exception as e: return {'no answer': type(e).__name__}


def app_in(token):
    """The app's number, which Meta packs into the first twelve characters of a Facebook-side token. Meta doesn't document this;
    it gives the right number for the well-known tokens of Meta's own apps (see the tests)."""
    plain = token
    for coded, real in (('ZB', '+'), ('ZC', '/'), ('ZD', '9'), ('ZA', 'Z')): plain = plain.replace(coded, real)
    try: raw = base64.b64decode(plain[:12], validate=True)
    except Exception: return None
    return int.from_bytes(raw[1:9], 'big') >> 2 if raw[:1] == b'\x10' else None


def no_token():
    try:
        with urllib.request.urlopen(f'https://graph.facebook.com/{version}/me', timeout=20) as a: return json.load(a)
    except urllib.error.HTTPError as e:
        try: return {'http': e.code, **json.load(e)}
        except Exception: return {'http': e.code}
    except Exception as e: return {'no answer': type(e).__name__}


if __name__ == '__main__':
    out = {'app number in the token': app_in(token), 'control, no token sent': no_token(), 'asked at': datetime.now(timezone.utc).isoformat(timespec='seconds'), 'token length': len(token), 'token starts': token[:4],
           'account': get(account, fields='username'), 'publishing limit': get(account + '/content_publishing_limit', fields='quota_usage'),
           'token owner': get('me', fields='id,name'), 'permissions': get('me/permissions'), 'app': get('app', fields='id,name,link'),
           'token check': get('debug_token', input_token=token), 'accounts shared': get('me/assigned_instagram_accounts', fields='id,username'),
           'instagram host': get('me', host='graph.instagram.com', fields='user_id,username')}
    open('answer.json', 'w').write(json.dumps(out, indent=1).replace(token, 'TOKEN'))
    print('Asked. The answer is in the locked block.')
