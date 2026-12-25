#!/usr/bin/env python3
"""One-time Google Drive sign-in. Prints the base64 value for the GDRIVE_TOKEN_JSON secret.

Usage:
  python3 drive_auth.py <client_id> <client_secret>

Requires: pip install google-auth-oauthlib
Create the client_id/client_secret as an OAuth client of type "Desktop app" in
Google Cloud, with the Google Drive API enabled.
"""
import base64
import json
import sys

from google_auth_oauthlib.flow import InstalledAppFlow

SCOPES = ["https://www.googleapis.com/auth/drive"]
TOKEN_URI = "https://oauth2.googleapis.com/token"


def main():
    if len(sys.argv) < 3:
        sys.exit("usage: drive_auth.py <client_id> <client_secret>")
    client_id, client_secret = sys.argv[1], sys.argv[2]
    client_config = {
        "installed": {
            "client_id": client_id,
            "client_secret": client_secret,
            "auth_uri": "https://accounts.google.com/o/oauth2/auth",
            "token_uri": TOKEN_URI,
            "redirect_uris": ["http://localhost"],
        }
    }
    flow = InstalledAppFlow.from_client_config(client_config, SCOPES)
    creds = flow.run_local_server(port=0, access_type="offline", prompt="consent")
    if not creds.refresh_token:
        sys.exit("Google did not return a refresh token; try again")
    blob = {
        "client_id": client_id,
        "client_secret": client_secret,
        "refresh_token": creds.refresh_token,
        "token_uri": TOKEN_URI,
        "scopes": SCOPES,
    }
    print(base64.b64encode(json.dumps(blob).encode()).decode())


if __name__ == "__main__":
    main()
