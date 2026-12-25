#!/usr/bin/env python3
"""Download or upload the links file with the Google Drive API.

Usage:
  drive_sync.py pull <local_file>
  drive_sync.py push <local_file>

Environment:
  GDRIVE_TOKEN_JSON  base64 JSON with client_id, client_secret and refresh_token
                     (make it with drive_auth.py and store it as a repo secret).
  GDRIVE_DIR         Drive folder name (default: insta-links).
"""
import base64
import io
import json
import os
import sys

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload, MediaIoBaseDownload

SCOPES = ["https://www.googleapis.com/auth/drive"]
FOLDER_MIME = "application/vnd.google-apps.folder"


def esc(name):
    return name.replace("\\", "\\\\").replace("'", "\\'")


def get_service():
    raw = os.environ.get("GDRIVE_TOKEN_JSON", "").strip()
    if not raw:
        sys.exit("GDRIVE_TOKEN_JSON is not set")
    info = json.loads(base64.b64decode(raw))
    creds = Credentials(
        None,
        refresh_token=info["refresh_token"],
        client_id=info["client_id"],
        client_secret=info["client_secret"],
        token_uri=info.get("token_uri", "https://oauth2.googleapis.com/token"),
        scopes=info.get("scopes", SCOPES),
    )
    creds.refresh(Request())
    return build("drive", "v3", credentials=creds, cache_discovery=False)


def find_folder(service, name):
    q = (f"name = '{esc(name)}' and mimeType = '{FOLDER_MIME}' "
         f"and trashed = false")
    files = service.files().list(q=q, fields="files(id)", spaces="drive").execute().get("files", [])
    return files[0]["id"] if files else None


def ensure_folder(service, name):
    folder_id = find_folder(service, name)
    if folder_id:
        return folder_id
    body = {"name": name, "mimeType": FOLDER_MIME}
    return service.files().create(body=body, fields="id").execute()["id"]


def find_file(service, folder_id, name):
    q = (f"name = '{esc(name)}' and '{folder_id}' in parents "
         f"and trashed = false")
    files = service.files().list(q=q, fields="files(id)", spaces="drive").execute().get("files", [])
    return files[0]["id"] if files else None


def pull(service, folder_name, remote_name, local_path):
    folder_id = find_folder(service, folder_name)
    if not folder_id:
        print(f"no Drive folder '{folder_name}' yet; nothing to pull")
        return
    file_id = find_file(service, folder_id, remote_name)
    if not file_id:
        print(f"no file '{remote_name}' in Drive folder '{folder_name}'; starting fresh")
        return
    request = service.files().get_media(fileId=file_id)
    buf = io.BytesIO()
    downloader = MediaIoBaseDownload(buf, request)
    done = False
    while not done:
        _, done = downloader.next_chunk()
    with open(local_path, "wb") as f:
        f.write(buf.getvalue())
    print(f"pulled {len(buf.getvalue())} bytes from Drive into {local_path}")


def push(service, folder_name, remote_name, local_path):
    folder_id = ensure_folder(service, folder_name)
    media = MediaFileUpload(local_path, mimetype="text/tab-separated-values")
    file_id = find_file(service, folder_id, remote_name)
    if file_id:
        service.files().update(fileId=file_id, media_body=media).execute()
        print(f"updated Drive file '{remote_name}' in folder '{folder_name}'")
    else:
        body = {"name": remote_name, "parents": [folder_id]}
        service.files().create(body=body, media_body=media, fields="id").execute()
        print(f"created Drive file '{remote_name}' in folder '{folder_name}'")


def main():
    if len(sys.argv) < 3 or sys.argv[1] not in ("pull", "push"):
        sys.exit("usage: drive_sync.py pull|push <local_file>")
    action, local_path = sys.argv[1], sys.argv[2]
    folder_name = os.environ.get("GDRIVE_DIR", "insta-links")
    remote_name = os.path.basename(local_path)
    service = get_service()
    if action == "pull":
        pull(service, folder_name, remote_name, local_path)
    else:
        push(service, folder_name, remote_name, local_path)


if __name__ == "__main__":
    main()
