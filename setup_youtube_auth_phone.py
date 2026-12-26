"""
Create youtube_token.json without a computer, using Google Cloud Shell
(https://shell.cloud.google.com) in a phone browser.

Upload the client_secret_*.json file to Cloud Shell first, then run:
    python3 setup_youtube_auth_phone.py

Needs only the Python standard library.
"""
import glob
import json
import os
import secrets
import sys
import urllib.error
import urllib.parse
import urllib.request

SCOPE      = "https://www.googleapis.com/auth/youtube.upload"
AUTH_URI   = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URI  = "https://oauth2.googleapis.com/token"
# Nothing listens here. The browser shows an error page, but its address
# contains the sign-in code, which the user pastes back.
REDIRECT   = "http://localhost:8765/"
TOKEN_FILE = "youtube_token.json"


def load_client():
    paths = {os.path.abspath(p) for folder in (".", os.path.expanduser("~"))
             for p in glob.glob(os.path.join(folder, "client_secret*.json"))}
    if not paths:
        sys.exit("❌ No client_secret*.json here. Upload it to Cloud Shell first.")
    path = max(paths, key=os.path.getmtime)
    with open(path) as f:
        data = json.load(f)
    if "installed" not in data:
        sys.exit("❌ That client is not a 'Desktop app'. Create a Desktop app client.")
    print(f"✅ Using {os.path.basename(path)}")
    return data["installed"]


def extract_code(pasted, state):
    """Return the sign-in code from the pasted localhost address."""
    query = urllib.parse.parse_qs(urllib.parse.urlsplit(pasted.strip()).query)
    if "error" in query:
        raise ValueError(f"Google said: {query['error'][0]}")
    if "code" not in query:
        raise ValueError("No code in that. Copy the WHOLE address, including ?...code=...")
    if query.get("state") != [state]:
        raise ValueError("That address is from an earlier attempt. Use the newest link.")
    return query["code"][0]


def exchange(client, code):
    body = urllib.parse.urlencode({
        "code": code,
        "client_id": client["client_id"],
        "client_secret": client["client_secret"],
        "redirect_uri": REDIRECT,
        "grant_type": "authorization_code",
    }).encode()
    try:
        with urllib.request.urlopen(TOKEN_URI, data=body, timeout=30) as resp:
            return json.load(resp)
    except urllib.error.HTTPError as e:
        sys.exit(f"❌ Google refused the code: {e.read().decode()}\n   Run this script again.")


def main():
    client = load_client()
    state = secrets.token_urlsafe(16)
    url = AUTH_URI + "?" + urllib.parse.urlencode({
        "client_id": client["client_id"],
        "redirect_uri": REDIRECT,
        "response_type": "code",
        "scope": SCOPE,
        "access_type": "offline",
        "prompt": "consent",
        "state": state,
    })
    print("\n1. Open this link and sign in with the account that OWNS the channel:\n")
    print(url)
    print("\n2. You will land on a 'site can't be reached' page. That is expected.")
    print("   Copy the whole address of that page (it starts with localhost).\n")

    while True:
        try:
            code = extract_code(input("3. Paste it here and press Enter: "), state)
            break
        except ValueError as e:
            print(f"❌ {e}\n")

    reply = exchange(client, code)
    if not reply.get("refresh_token"):
        sys.exit("❌ Google sent no refresh token. Run this script again.")
    if SCOPE not in reply.get("scope", "").split():
        sys.exit("❌ Upload permission was not granted. Run again and allow it.")

    token = json.dumps({
        "token":         reply["access_token"],
        "refresh_token": reply["refresh_token"],
        "token_uri":     TOKEN_URI,
        "client_id":     client["client_id"],
        "client_secret": client["client_secret"],
        "scopes":        [SCOPE],
    }, indent=2)
    with open(os.open(TOKEN_FILE, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as f:
        f.write(token)

    print(f"\n✅ Token saved to {TOKEN_FILE}. Copy everything from {{ to }} into the")
    print("   GitHub secret YOUTUBE_TOKEN_JSON. Do not share it with anyone.\n")
    print(token)


if __name__ == "__main__":
    main()
