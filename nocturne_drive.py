"""Google Drive backup upload for Nocturne. Standard library only (no Google SDK).

OAuth 2.0 desktop flow: loopback redirect on 127.0.0.1 with PKCE (S256).
Scope drive.file limits access to files this app creates.
"""
import base64
import hashlib
import json
import secrets
import time
import urllib.error
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer

AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"
REVOKE_URL = "https://oauth2.googleapis.com/revoke"
FILES_URL = "https://www.googleapis.com/drive/v3/files"
UPLOAD_URL = "https://www.googleapis.com/upload/drive/v3/files?uploadType=resumable"
SCOPE = "https://www.googleapis.com/auth/drive.file"
FOLDER_NAME = "Nocturne Backups"
FOLDER_MIME = "application/vnd.google-apps.folder"
CHUNK = 256 * 1024 * 4  # resumable chunks must be multiples of 256 KB


class DriveError(Exception):
    pass


class DriveAuthExpired(DriveError):
    pass


def load_client_config(path: str) -> dict:
    """Read the 'Desktop app' OAuth client JSON downloaded from Google Cloud Console."""
    try:
        with open(path, "r", encoding="utf-8") as handle:
            installed = json.load(handle)["installed"]
        return {"client_id": installed["client_id"], "client_secret": installed.get("client_secret", "")}
    except (OSError, ValueError, KeyError, TypeError) as error:
        raise DriveError("That isn't a 'Desktop app' OAuth client file from Google Cloud Console.") from error


def _request(url: str, *, method="GET", data=None, headers=None, timeout=60):
    """Return (status, headers, body). HTTP error statuses are returned, not raised."""
    request = urllib.request.Request(url, data=data, headers=headers or {}, method=method)
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return response.status, response.headers, response.read()
    except urllib.error.HTTPError as error:
        return error.code, error.headers, error.read()
    except (urllib.error.URLError, OSError) as error:
        raise DriveError(f"Network error: {getattr(error, 'reason', error)}") from error


def _json(status: int, body: bytes, what: str) -> dict:
    if status == 401:
        raise DriveAuthExpired("Google sign-in expired. Connect again.")
    if not 200 <= status < 300:
        raise DriveError(f"{what} failed (HTTP {status}): {body[:300].decode('utf-8', 'replace')}")
    return json.loads(body or b"{}")


def _token_request(fields: dict) -> dict:
    status, _, body = _request(
        TOKEN_URL, method="POST", data=urllib.parse.urlencode(fields).encode(),
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )
    if status == 400 and b"invalid_grant" in body:
        raise DriveAuthExpired("Google sign-in expired or was revoked. Connect again.")
    return _json(status, body, "Google sign-in")


def sign_in(client: dict, open_browser, cancelled=lambda: False, timeout: float = 180) -> str:
    """Run the browser sign-in and return a refresh token."""
    verifier = secrets.token_urlsafe(64)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    state = secrets.token_urlsafe(24)
    outcome: dict = {}

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            query = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            # Ignore favicon requests and anything without our state value.
            if query.get("state", [""])[0] != state:
                self.send_response(404)
                self.end_headers()
                return
            outcome["code"] = query.get("code", [""])[0]
            outcome["error"] = query.get("error", [""])[0]
            self.send_response(200)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.end_headers()
            self.wfile.write(b"You can close this tab and return to Nocturne.")

        def log_message(self, *args):
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    server.timeout = 0.25
    try:
        redirect = f"http://127.0.0.1:{server.server_port}"
        open_browser(AUTH_URL + "?" + urllib.parse.urlencode({
            "client_id": client["client_id"], "redirect_uri": redirect, "response_type": "code",
            "scope": SCOPE, "state": state, "code_challenge": challenge, "code_challenge_method": "S256",
        }))
        deadline = time.monotonic() + timeout
        while not outcome:
            if cancelled():
                raise DriveError("Sign-in cancelled.")
            if time.monotonic() > deadline:
                raise DriveError("Sign-in timed out.")
            server.handle_request()
    finally:
        server.server_close()

    if outcome.get("error") or not outcome.get("code"):
        raise DriveError(f"Google sign-in was not completed ({outcome.get('error') or 'no code'}).")
    fields = {
        "client_id": client["client_id"], "code": outcome["code"], "code_verifier": verifier,
        "grant_type": "authorization_code", "redirect_uri": redirect,
    }
    if client.get("client_secret"):
        fields["client_secret"] = client["client_secret"]
    token = _token_request(fields).get("refresh_token")
    if not token:
        raise DriveError("Google did not return a refresh token.")
    return token


def access_token(client: dict, refresh_token: str) -> str:
    fields = {"client_id": client["client_id"], "grant_type": "refresh_token", "refresh_token": refresh_token}
    if client.get("client_secret"):
        fields["client_secret"] = client["client_secret"]
    return _token_request(fields)["access_token"]


def revoke(refresh_token: str):
    _request(REVOKE_URL, method="POST", data=urllib.parse.urlencode({"token": refresh_token}).encode(),
             headers={"Content-Type": "application/x-www-form-urlencoded"}, timeout=15)


def ensure_backup_folder(token: str) -> str:
    auth = {"Authorization": f"Bearer {token}"}
    query = urllib.parse.urlencode({
        "q": f"name = '{FOLDER_NAME}' and mimeType = '{FOLDER_MIME}' and trashed = false",
        "fields": "files(id)",
    })
    status, _, body = _request(f"{FILES_URL}?{query}", headers=auth)
    found = _json(status, body, "Looking up the backup folder").get("files") or []
    if found:
        return found[0]["id"]
    status, _, body = _request(
        FILES_URL, method="POST", data=json.dumps({"name": FOLDER_NAME, "mimeType": FOLDER_MIME}).encode(),
        headers={**auth, "Content-Type": "application/json; charset=UTF-8"},
    )
    return _json(status, body, "Creating the backup folder")["id"]


def upload(token: str, folder_id: str, name: str, data: bytes,
           progress=lambda percent: None, cancelled=lambda: False, chunk: int = CHUNK) -> str:
    """Resumable upload. Returns the new Drive file id."""
    total = len(data)
    if not total:
        raise DriveError("There is nothing to upload.")
    status, headers, body = _request(
        UPLOAD_URL, method="POST",
        data=json.dumps({"name": name, "parents": [folder_id]}).encode(),
        headers={
            "Authorization": f"Bearer {token}", "Content-Type": "application/json; charset=UTF-8",
            "X-Upload-Content-Type": "application/octet-stream", "X-Upload-Content-Length": str(total),
        },
    )
    if status != 200 or not headers.get("Location"):
        _json(status, body, "Starting the upload")
        raise DriveError("Google did not return an upload address.")
    session = headers["Location"]

    sent, failures, query_only = 0, 0, False
    progress(0)
    while True:
        if cancelled():
            raise DriveError("Upload cancelled.")
        if query_only:  # ask the server how much it has before resending
            piece, content_range = b"", f"bytes */{total}"
        else:
            piece = data[sent:sent + chunk]
            content_range = f"bytes {sent}-{sent + len(piece) - 1}/{total}"
        try:
            status, headers, body = _request(
                session, method="PUT", data=piece,
                headers={"Content-Length": str(len(piece)), "Content-Range": content_range},
                timeout=120,
            )
        except DriveError:
            status, headers, body = 503, {}, b""
        if status in (200, 201):
            progress(100)
            return json.loads(body)["id"]
        if status == 308:
            received = headers.get("Range")
            confirmed = int(received.rsplit("-", 1)[1]) + 1 if received else 0
            if confirmed > sent:
                failures = 0
            elif not query_only:
                failures += 1
            sent, query_only = confirmed, False
            progress(min(99, sent * 100 // total))
        elif status >= 500:
            failures += 1
            query_only = True
            time.sleep(min(2 ** failures, 16) if failures < 6 else 0)
        else:
            _json(status, body, "Uploading")
            raise DriveError(f"Unexpected upload response (HTTP {status}).")
        if failures >= 6:
            raise DriveError("The upload kept failing. Check your connection and try again.")
