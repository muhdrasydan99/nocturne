"""PIN verification, crash-safe re-keying and profile backup archives for Nocturne.

No Qt and no lyric_engine imports: the vault read/write functions are passed in.
"""
import contextlib
import hashlib
import hmac
import io
import json
import os
import re
import secrets
import shutil
import zipfile

PBKDF2_ITERATIONS = 600_000
_PREFIX = "pbkdf2_sha256"

REKEY_DIR = ".rekey_backup"
DRIVE_STATE_FILE = "google_drive.json"
BACKUP_MANIFEST = "nocturne_backup.json"
ARCHIVE_MAGIC = b"NOCBK1"

ROOT_VAULT_FILES = (
    "settings.json", "custom_slang.json", "language_packs.json",
    "pronunciations.json", DRIVE_STATE_FILE,
)
VAULT_FOLDERS = ("tracks_vault",)


# ---------------------------------------------------------------- PIN verifier
def make_pin_verifier(pin: str, iterations: int = PBKDF2_ITERATIONS) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", pin.strip().encode("utf-8"), salt, iterations)
    return f"{_PREFIX}${iterations}${salt.hex()}${digest.hex()}"


def _legacy_pin_hash(pin: str) -> str:
    return hashlib.sha256(f"nocturne_salt_{pin.strip()}".encode("utf-8")).hexdigest()


def is_legacy_verifier(stored: str) -> bool:
    return bool(stored) and not stored.startswith(_PREFIX + "$")


def check_pin(pin: str, stored: str) -> bool:
    if not stored or not pin.strip():
        return False
    if is_legacy_verifier(stored):
        return hmac.compare_digest(_legacy_pin_hash(pin), stored)
    try:
        _, iterations, salt_hex, digest_hex = stored.split("$")
        digest = hashlib.pbkdf2_hmac(
            "sha256", pin.strip().encode("utf-8"), bytes.fromhex(salt_hex), int(iterations)
        )
    except ValueError:
        return False
    return hmac.compare_digest(digest.hex(), digest_hex)


def pin_style(pin: str) -> int:
    """Number of segmented boxes for a 4-8 digit PIN; 0 means free-text passphrase."""
    pin = pin.strip()
    return len(pin) if pin.isascii() and pin.isdigit() and 4 <= len(pin) <= 8 else 0


def new_pin_problem(pin: str, confirm: str) -> str:
    """Inline validation message for a new PIN or passphrase; empty when acceptable."""
    if pin != pin.strip():
        return "Remove the spaces at the start or end."
    if len(pin) < 4:
        return "Use at least 4 characters."
    if len(pin) > 64:
        return "Use 64 characters or fewer."
    if pin != confirm:
        return "The two entries don't match."
    return ""


# ---------------------------------------------------------------- crash-safe re-key
class RekeyError(Exception):
    pass


def vault_files(profile_dir: str) -> list[str]:
    found = [os.path.join(profile_dir, n) for n in ROOT_VAULT_FILES]
    for folder in VAULT_FOLDERS:
        path = os.path.join(profile_dir, folder)
        if os.path.isdir(path):
            found += [os.path.join(path, n) for n in sorted(os.listdir(path)) if n.endswith(".json")]
    return [p for p in found if os.path.isfile(p) and os.path.getsize(p) > 0]


def _snapshot(profile_dir: str, files: list[str]):
    final = os.path.join(profile_dir, REKEY_DIR)
    staging = final + ".tmp"
    shutil.rmtree(staging, ignore_errors=True)
    os.makedirs(staging)
    meta = os.path.join(profile_dir, "profile_meta.json")
    for path in files + ([meta] if os.path.isfile(meta) else []):
        target = os.path.join(staging, os.path.relpath(path, profile_dir))
        os.makedirs(os.path.dirname(target), exist_ok=True)
        shutil.copy2(path, target)
    os.replace(staging, final)  # only a complete snapshot ever gets the real name


def recover_interrupted_rekey(profile_dir: str) -> bool:
    """If a PIN change was cut off, put every file back as it was. True if restored."""
    backup = os.path.join(profile_dir, REKEY_DIR)
    shutil.rmtree(backup + ".tmp", ignore_errors=True)
    shutil.rmtree(backup + ".done", ignore_errors=True)
    if not os.path.isdir(backup):
        return False
    for root, _, names in os.walk(backup):
        for name in names:
            source = os.path.join(root, name)
            target = os.path.join(profile_dir, os.path.relpath(source, backup))
            os.makedirs(os.path.dirname(target), exist_ok=True)
            shutil.copy2(source, target)
    shutil.rmtree(backup)
    return True


@contextlib.contextmanager
def protected(profile_dir: str):
    """Restore every vault file if the enclosed rewrite fails or is interrupted."""
    recover_interrupted_rekey(profile_dir)
    _snapshot(profile_dir, vault_files(profile_dir))
    try:
        yield
    except BaseException:
        recover_interrupted_rekey(profile_dir)
        raise
    _commit(profile_dir)


def _commit(profile_dir: str):
    # Renaming first means a crash during cleanup can't trigger a restore.
    backup = os.path.join(profile_dir, REKEY_DIR)
    os.replace(backup, backup + ".done")
    shutil.rmtree(backup + ".done", ignore_errors=True)


def safe_rekey(profile_dir: str, *, read, apply_new_meta, activate_new, activate_old, write):
    """Re-encrypt every vault file, or leave the profile exactly as it was.

    read(path, default) -> data        apply_new_meta()  saves the new salt/verifier
    activate_new() -> new key          activate_old()    restores the previous key
    write(path, data, new_key)
    """
    recover_interrupted_rekey(profile_dir)
    files = vault_files(profile_dir)
    missing = object()

    # 1. Everything must decrypt before anything is changed.
    loaded, unreadable = [], []
    for path in files:
        try:
            data = read(path, missing)
        except Exception:
            data = missing
        if (data is missing or data is None) and os.path.basename(path) == DRIVE_STATE_FILE:
            continue  # only a sign-in token: left as is, the user can reconnect
        if data is missing or data is None:
            unreadable.append(os.path.relpath(path, profile_dir))
        else:
            loaded.append((path, data))
    if unreadable:
        raise RekeyError(
            "Nothing was changed. These files could not be decrypted: " + ", ".join(unreadable[:5])
            + (f" (+{len(unreadable) - 5} more)" if len(unreadable) > 5 else "")
        )

    # 2. Snapshot, rewrite, and read every file back.
    _snapshot(profile_dir, files)
    try:
        apply_new_meta()
        key = activate_new()
        for path, data in loaded:
            write(path, data, key)
        for path, data in loaded:
            if read(path, missing) != data:
                raise RekeyError(f"Verification failed for {os.path.relpath(path, profile_dir)}")
    except BaseException as error:
        recover_interrupted_rekey(profile_dir)
        activate_old()
        raise RekeyError(f"The change was rolled back. Cause: {error}") from error

    # 3. Commit.
    _commit(profile_dir)


# ---------------------------------------------------------------- backup archives
def build_profile_zip(profile_dir: str, profile_name: str) -> bytes:
    """Zip a profile, leaving out the Google sign-in token and re-key leftovers."""
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as zf:
        for root, folders, names in os.walk(profile_dir):
            folders[:] = [f for f in folders if not f.startswith(REKEY_DIR)]
            for name in names:
                if name in (DRIVE_STATE_FILE, BACKUP_MANIFEST):
                    continue
                path = os.path.join(root, name)
                zf.write(path, os.path.relpath(path, profile_dir))
        zf.writestr(BACKUP_MANIFEST, json.dumps({"profile": profile_name}))
    return buffer.getvalue()


def _archive_cipher(passphrase: str, salt: bytes):
    try:
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    except ImportError as error:
        raise RuntimeError(
            "Encrypted backups need the 'cryptography' package (pip install cryptography)."
        ) from error
    return AESGCM(hashlib.pbkdf2_hmac("sha256", passphrase.encode("utf-8"), salt, PBKDF2_ITERATIONS, 32))


def encrypt_archive(data: bytes, passphrase: str) -> bytes:
    salt, nonce = secrets.token_bytes(16), secrets.token_bytes(12)
    header = ARCHIVE_MAGIC + salt + nonce
    return header + _archive_cipher(passphrase, salt).encrypt(nonce, data, header)


def is_encrypted_archive(data: bytes) -> bool:
    return data.startswith(ARCHIVE_MAGIC)


def decrypt_archive(data: bytes, passphrase: str) -> bytes:
    head = len(ARCHIVE_MAGIC)
    header, body = data[:head + 28], data[head + 28:]
    salt, nonce = header[head:head + 16], header[head + 16:]
    cipher = _archive_cipher(passphrase, salt)
    try:
        return cipher.decrypt(nonce, body, header)
    except Exception as error:
        raise ValueError("Wrong backup passphrase, or the file is damaged.") from error


def backup_source_name(zip_bytes: bytes, filename: str) -> str:
    """Original profile name: from the manifest, else from the backup's file name."""
    with zipfile.ZipFile(io.BytesIO(zip_bytes)) as zf:
        if BACKUP_MANIFEST in zf.namelist():
            try:
                name = str(json.loads(zf.read(BACKUP_MANIFEST)).get("profile") or "")
            except (ValueError, AttributeError):
                name = ""
            if name and name == os.path.basename(name):
                return name
    stem = os.path.basename(filename)
    for suffix in (".enc", ".zip"):
        if stem.lower().endswith(suffix):
            stem = stem[: -len(suffix)]
    stem = re.sub(r"^NOCTURNE_Backup_", "", stem)
    return re.sub(r"_\d{8}_\d{4}(\d{2})?( \(\d+\))?$", "", stem)


def extract_profile_zip(zip_bytes: bytes, target_dir: str):
    """Extract into a new folder; removes the folder again if anything goes wrong."""
    with zipfile.ZipFile(io.BytesIO(zip_bytes)) as zf:
        names = zf.namelist()
        if not any(n == "profile_meta.json" or n == "settings.json" or n.startswith("tracks_vault/")
                   or n.endswith(".json") for n in names if n != BACKUP_MANIFEST):
            raise ValueError("This ZIP doesn't look like a Nocturne profile backup.")
        os.makedirs(target_dir)  # fails rather than merging into an existing profile
        try:
            zf.extractall(target_dir)
            os.makedirs(os.path.join(target_dir, "tracks_vault"), exist_ok=True)
            for extra in (BACKUP_MANIFEST, DRIVE_STATE_FILE):
                path = os.path.join(target_dir, extra)
                if os.path.exists(path):
                    os.remove(path)
        except BaseException:
            shutil.rmtree(target_dir, ignore_errors=True)
            raise
