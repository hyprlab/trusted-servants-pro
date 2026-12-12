# SPDX-License-Identifier: AGPL-3.0-or-later
"""Per-site public-key end-to-end encryption for off-site backups.

Each site connected to a TS Pro Backup server has a keypair. The **public**
key lives on the backup server, which hands it to the TS Pro portal over
``/api/v1/ping``; the **private** key is shown to the operator once, when
the keypair is created, and is stored nowhere. The portal encrypts every
archive to the public key before it leaves, so the backup server holds only
ciphertext it has no key for. The operator supplies the private key at
restore time.

This file is the same, byte for byte, in both repositories (``tspro`` and
``tspro-backup``): the portal encrypts with one copy and decrypts with
either. Change it in both or not at all.

Two generations of key and envelope exist. New keypairs are always the
second; the first is kept so archives made before a rotation still restore.

``TSPEPK02``: hybrid, post-quantum (current)
============================================

An archive stays secret unless **both** X25519 and ML-KEM-1024 (FIPS 203)
are broken: a quantum computer that breaks X25519 is not enough, nor is a
flaw found in ML-KEM.

Keys::

    private  'tspsk2_' + base64url(seed, 32 bytes)
             SHAKE256('tspro-backup-e2ee-v2 key' || seed) -> 96 bytes:
               ML-KEM-1024 seed (64) || X25519 private key (32)
    public   'tsppk2_' + base64url(ML-KEM-1024 public key (1568)
                                   || X25519 public key (32))

Envelope (binary, no trailing newline)::

    header, 1616 bytes
      [magic 8 bytes 'TSPEPK02']
      [key id 8 bytes: SHA-256(recipient public key bytes)[:8]]
      [ML-KEM-1024 ciphertext 1568 bytes]
      [ephemeral X25519 public key 32 bytes]
    body
      [chunk]...  each up to 1 MiB of plaintext, sealed with AES-256-GCM
                  (ciphertext || 16-byte tag)
        nonce = chunk counter (11 bytes, big endian) || last flag (1 byte)

The body always has at least one chunk, and only the final chunk carries
last flag 1, so a blob cut off at a chunk boundary fails to verify. A chunk
is written out only after its tag has verified.

Key::

    K = SHA3-256('tspro-backup-e2ee-v2' || ss_mlkem || ss_x25519
                 || header || recipient public key bytes)

Every field is fixed length. Hashing in the whole header and the
recipient's key binds the key to this exact envelope and recipient. The key
id is a hint, not a secret: it lets the backup server, which has no private
key, refuse an upload encrypted to the wrong key, and lets a restore say
"wrong key" instead of "corrupted".

``TSPEPK01``: X25519 only (legacy, still decrypted)
===================================================

Keys are ``tsppk_`` / ``tspsk_`` + base64url of the raw 32-byte X25519 key.
Envelope::

    [magic 8 bytes 'TSPEPK01']
    [ephemeral X25519 public key 32 bytes]
    [nonce 12 bytes]
    [AES-256-GCM ciphertext, one stream]
    [GCM tag 16 bytes]

``K = HKDF-SHA256(X25519(e, R), salt=E || R, info='tspro-backup-e2ee-v1')``.
A recorded ``TSPEPK01`` archive can be decrypted by anyone who later breaks
X25519, which is why keypairs should be rotated to the current generation.

Both generations walk the input in 1 MiB blocks, so a multi-GB archive
costs O(1) memory.
"""
from __future__ import annotations

import base64
import hashlib
import os

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import mlkem
from cryptography.hazmat.primitives.asymmetric.x25519 import (
    X25519PrivateKey, X25519PublicKey)
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from cryptography.hazmat.primitives.serialization import (
    Encoding, PrivateFormat, PublicFormat, NoEncryption)


MAGIC_V1 = b"TSPEPK01"
MAGIC_V2 = b"TSPEPK02"
MAGIC = MAGIC_V2            # what new archives are written as
_MAGIC_LEN = 8
EXT = ".enc"
ALG_V1 = "TSPEPK01"
ALG_V2 = "TSPEPK02"

PUB_PREFIX = "tsppk2_"
PRIV_PREFIX = "tspsk2_"
PUB_PREFIX_V1 = "tsppk_"
PRIV_PREFIX_V1 = "tspsk_"

_BLOCK = 1024 * 1024        # plaintext per chunk (v2) / per read (v1)
_TAG_LEN = 16
_KEY_LEN = 32               # AES-256
_X_LEN = 32                 # X25519 public or private key

# v1
_NONCE_LEN = 12
_HKDF_INFO = b"tspro-backup-e2ee-v1"

# v2
_SEED_LEN = 32
_MLKEM_PK_LEN = 1568
_MLKEM_CT_LEN = 1568
_PUB_LEN = _MLKEM_PK_LEN + _X_LEN
_KEY_ID_LEN = 8
HEADER_LEN = _MAGIC_LEN + _KEY_ID_LEN + _MLKEM_CT_LEN + _X_LEN   # 1616
_SEALED = _BLOCK + _TAG_LEN
_KEY_LABEL = b"tspro-backup-e2ee-v2 key"
_KDF_LABEL = b"tspro-backup-e2ee-v2"


class E2EEKeyError(Exception):
    """Raised when a public or private key string is malformed, or is the
    wrong generation for what it is being used on."""


class E2EEDecryptError(Exception):
    """Raised when decryption fails: wrong private key, a truncated or
    corrupted blob, or bad magic bytes."""


# ── key encoding ────────────────────────────────────────────────────────
def _b64e(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _b64d(text: str) -> bytes:
    pad = "=" * (-len(text) % 4)
    return base64.urlsafe_b64decode(text + pad)


def key_version(key: str) -> int:
    """1 or 2 for a public or private key string. Raises ``E2EEKeyError``
    for anything else."""
    key = key or ""
    if key.startswith((PUB_PREFIX, PRIV_PREFIX)):
        return 2
    if key.startswith((PUB_PREFIX_V1, PRIV_PREFIX_V1)):
        return 1
    raise E2EEKeyError("not a TS Pro Backup key")


def is_post_quantum(public_key: str) -> bool:
    """True for a current-generation (hybrid) public key."""
    return bool(public_key) and public_key.startswith(PUB_PREFIX)


def algorithm(public_key: str) -> str:
    """The envelope a public key encrypts to: ``TSPEPK02`` or ``TSPEPK01``."""
    return ALG_V2 if key_version(public_key) == 2 else ALG_V1


# v1 keys
def _load_public_v1(public_key: str) -> X25519PublicKey:
    if not public_key or not public_key.startswith(PUB_PREFIX_V1):
        raise E2EEKeyError("not a tsppk_ public key")
    try:
        raw = _b64d(public_key[len(PUB_PREFIX_V1):])
        if len(raw) != _X_LEN:
            raise E2EEKeyError("public key wrong length")
        return X25519PublicKey.from_public_bytes(raw)
    except E2EEKeyError:
        raise
    except Exception as exc:  # noqa: BLE001
        raise E2EEKeyError(f"invalid public key: {exc}") from exc


def _load_private_v1(private_key: str) -> X25519PrivateKey:
    if not private_key or not private_key.startswith(PRIV_PREFIX_V1):
        raise E2EEKeyError("not a tspsk_ private key")
    try:
        raw = _b64d(private_key[len(PRIV_PREFIX_V1):])
        if len(raw) != _KEY_LEN:
            raise E2EEKeyError("private key wrong length")
        return X25519PrivateKey.from_private_bytes(raw)
    except E2EEKeyError:
        raise
    except Exception as exc:  # noqa: BLE001
        raise E2EEKeyError(f"invalid private key: {exc}") from exc


# v2 keys
def _expand_seed(seed: bytes):
    okm = hashlib.shake_256(_KEY_LABEL + seed).digest(96)
    return (mlkem.MLKEM1024PrivateKey.from_seed_bytes(okm[:64]),
            X25519PrivateKey.from_private_bytes(okm[64:]))


def _load_private_v2(private_key: str):
    if not private_key or not private_key.startswith(PRIV_PREFIX):
        raise E2EEKeyError("not a tspsk2_ private key")
    try:
        seed = _b64d(private_key[len(PRIV_PREFIX):])
    except Exception as exc:  # noqa: BLE001
        raise E2EEKeyError(f"invalid private key: {exc}") from exc
    if len(seed) != _SEED_LEN:
        raise E2EEKeyError("private key wrong length")
    return _expand_seed(seed)


def _public_raw_v2(public_key: str) -> bytes:
    if not public_key or not public_key.startswith(PUB_PREFIX):
        raise E2EEKeyError("not a tsppk2_ public key")
    try:
        raw = _b64d(public_key[len(PUB_PREFIX):])
    except Exception as exc:  # noqa: BLE001
        raise E2EEKeyError(f"invalid public key: {exc}") from exc
    if len(raw) != _PUB_LEN:
        raise E2EEKeyError("public key wrong length")
    return raw


def _raw_of_v2(mlkem_priv, x_priv) -> bytes:
    return (mlkem_priv.public_key().public_bytes_raw()
            + x_priv.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw))


def generate_keypair() -> tuple[str, str]:
    """Return ``(public_key, private_key)`` as ``tsppk2_…`` / ``tspsk2_…``
    strings: a current-generation (hybrid) keypair. The private key is the
    secret the operator must keep."""
    seed = os.urandom(_SEED_LEN)
    return PUB_PREFIX + _b64e(_raw_of_v2(*_expand_seed(seed))), PRIV_PREFIX + _b64e(seed)


def generate_keypair_v1() -> tuple[str, str]:
    """A legacy X25519-only keypair (``tsppk_…`` / ``tspsk_…``). For tests
    of the old envelope; nothing issues these any more."""
    priv = X25519PrivateKey.generate()
    priv_raw = priv.private_bytes(Encoding.Raw, PrivateFormat.Raw, NoEncryption())
    pub_raw = priv.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
    return PUB_PREFIX_V1 + _b64e(pub_raw), PRIV_PREFIX_V1 + _b64e(priv_raw)


def public_from_private(private_key: str) -> str:
    """Derive the public key string from a private key string of either
    generation.

    The remote-restore endpoint uses it to confirm a supplied private key
    matches the public key on file for the target *before* applying a
    destructive restore, so a stolen restore token alone can't push an
    archive encrypted under an attacker's own key. Raises ``E2EEKeyError``
    on a malformed private key."""
    private_key = private_key or ""
    if private_key.startswith(PRIV_PREFIX):
        return PUB_PREFIX + _b64e(_raw_of_v2(*_load_private_v2(private_key)))
    priv = _load_private_v1(private_key)
    pub_raw = priv.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
    return PUB_PREFIX_V1 + _b64e(pub_raw)


def _public_bytes(public_key: str) -> bytes:
    if public_key.startswith(PUB_PREFIX):
        return _public_raw_v2(public_key)
    if public_key.startswith(PUB_PREFIX_V1):
        return _b64d(public_key[len(PUB_PREFIX_V1):])
    return b""


def fingerprint(public_key: str) -> str:
    """Short, stable id for a public key, for comparing by eye in the two
    consoles: the start of its SHA-256, in groups of four. A current key
    shows 40 hex digits (160 bits); a legacy key the 16 it always showed."""
    try:
        raw = _public_bytes(public_key or "")
    except Exception:  # noqa: BLE001
        raw = b""
    if not raw:
        return "—"
    n = 40 if public_key.startswith(PUB_PREFIX) else 16
    digest = hashlib.sha256(raw).hexdigest()[:n]
    return ":".join(digest[i:i + 4] for i in range(0, n, 4))


def _key_id(pub_raw: bytes) -> bytes:
    return hashlib.sha256(pub_raw).digest()[:_KEY_ID_LEN]


# ── envelope detection ──────────────────────────────────────────────────
def head_is_e2ee(blob: bytes) -> bool:
    """True iff ``blob`` begins with a public-key envelope magic."""
    return blob[:_MAGIC_LEN] in (MAGIC_V1, MAGIC_V2)


def envelope_version(path: str) -> int:
    """2 or 1 for a public-key envelope at ``path``, 0 for anything else."""
    try:
        with open(path, "rb") as f:
            head = f.read(_MAGIC_LEN)
    except OSError:
        return 0
    return 2 if head == MAGIC_V2 else 1 if head == MAGIC_V1 else 0


def is_encrypted(path: str) -> bool:
    """True iff the file at ``path`` is a public-key envelope."""
    return envelope_version(path) != 0


def envelope_key_hint(path: str) -> str:
    """The start of the fingerprint of the key a ``TSPEPK02`` blob was
    encrypted to (its first 16 hex digits), or '' when unknown. Lets an
    operator with several saved keys pick the right one."""
    try:
        with open(path, "rb") as f:
            head = f.read(_MAGIC_LEN + _KEY_ID_LEN)
    except OSError:
        return ""
    if head[:_MAGIC_LEN] != MAGIC_V2 or len(head) != _MAGIC_LEN + _KEY_ID_LEN:
        return ""
    digest = head[_MAGIC_LEN:].hex()
    return ":".join(digest[i:i + 4] for i in range(0, 16, 4))


def envelope_problem(path: str, public_key: str | None = None) -> str | None:
    """Why ``path`` is not an acceptable public-key envelope, or None if it
    is. With ``public_key``, the envelope must also be of that key's
    generation and, for ``TSPEPK02``, addressed to that key.

    IMPORTANT: this is a STRUCTURAL check, not proof the body is genuine
    ciphertext. It needs no private key, so the backup server can run it on
    an upload, but for the same reason it cannot verify a tag: a caller
    with a valid site API key could still shape plaintext like an envelope.
    It rejects uploads that are not envelopes, are cut short, or (for
    ``TSPEPK02``) are encrypted to some other key."""
    try:
        size = os.path.getsize(path)
        with open(path, "rb") as f:
            head = f.read(_MAGIC_LEN + _KEY_ID_LEN)
            magic = head[:_MAGIC_LEN]
            if magic == MAGIC_V1:
                eph = f.read(_X_LEN)
    except OSError as exc:
        return f"unreadable: {exc}"
    want = key_version(public_key) if public_key else 0
    if magic == MAGIC_V2:
        if want == 1:
            return "it is a TSPEPK02 envelope, but this site's key is an older TSPEPK01 key"
        body = size - HEADER_LEN
        if body < _TAG_LEN or 0 < body % _SEALED < _TAG_LEN:
            return "the envelope is truncated"
        if want == 2 and head[_MAGIC_LEN:] != _key_id(_public_raw_v2(public_key)):
            return "it is encrypted to a different key than this site's"
        return None
    if magic == MAGIC_V1:
        if want == 2:
            return ("it is an older TSPEPK01 envelope, but this site's key is a "
                    "post-quantum TSPEPK02 key")
        if size < _MAGIC_LEN + _X_LEN + _NONCE_LEN + _TAG_LEN or len(eph) != _X_LEN:
            return "the envelope is truncated"
        try:
            X25519PublicKey.from_public_bytes(eph)  # length/format sanity
        except Exception:  # noqa: BLE001
            return "the envelope header is malformed"
        return None
    return "it is not a TS Pro Backup public-key envelope"


def file_is_well_formed_envelope(path: str) -> bool:
    """True iff ``path`` is shaped like a public-key envelope of either
    generation. See ``envelope_problem`` for what that does and does not
    prove."""
    return envelope_problem(path) is None


# ── encrypt / decrypt ───────────────────────────────────────────────────
def encrypt_to_pubkey(src_path: str, dst_path: str, public_key: str) -> None:
    """Stream-encrypt ``src_path`` to ``dst_path`` for the holder of the
    private key matching ``public_key``. A ``tsppk2_…`` key gives a
    ``TSPEPK02`` envelope; a legacy ``tsppk_…`` key a ``TSPEPK01`` one, so a
    target whose keypair has not been rotated yet keeps backing up."""
    if (public_key or "").startswith(PUB_PREFIX):
        _encrypt_v2(src_path, dst_path, public_key)
    else:
        _encrypt_v1(src_path, dst_path, public_key)


def decrypt_with_privkey(src_path: str, dst_path: str, private_key: str) -> None:
    """Stream-decrypt a public-key envelope of either generation at
    ``src_path`` to ``dst_path``.

    Raises ``E2EEDecryptError`` on any failure (wrong key, bad magic,
    truncation, tampering) and ``E2EEKeyError`` on a malformed key."""
    private_key = (private_key or "").strip()
    version = envelope_version(src_path)
    if version == 0:
        raise E2EEDecryptError("not a TS Pro Backup public-key envelope")
    key_gen = key_version(private_key)
    if private_key.startswith((PUB_PREFIX, PUB_PREFIX_V1)):
        raise E2EEKeyError("that is a public key; the private key is needed")
    if version == 2 and key_gen == 1:
        raise E2EEDecryptError(
            "this archive was encrypted to a post-quantum key (tspsk2_…); the key "
            "supplied is an older tspsk_ key, from before the keypair was rotated")
    if version == 1 and key_gen == 2:
        raise E2EEDecryptError(
            "this archive was encrypted to an older key (tspsk_…), from before the "
            "keypair was rotated; the key supplied is the newer tspsk2_ key")
    if version == 2:
        _decrypt_v2(src_path, dst_path, private_key)
    else:
        _decrypt_v1(src_path, dst_path, private_key)


# v2
def _derive_v2(ss_mlkem: bytes, ss_x: bytes, header: bytes, pub_raw: bytes) -> bytes:
    return hashlib.sha3_256(_KDF_LABEL + ss_mlkem + ss_x + header + pub_raw).digest()


def _nonce_v2(counter: int, last: bool) -> bytes:
    return counter.to_bytes(11, "big") + (b"\x01" if last else b"\x00")


def _encrypt_v2(src_path: str, dst_path: str, public_key: str) -> None:
    pub_raw = _public_raw_v2(public_key)
    try:
        mlkem_pub = mlkem.MLKEM1024PublicKey.from_public_bytes(pub_raw[:_MLKEM_PK_LEN])
        x_pub = X25519PublicKey.from_public_bytes(pub_raw[_MLKEM_PK_LEN:])
        ss_mlkem, ct_mlkem = mlkem_pub.encapsulate()
        ephemeral = X25519PrivateKey.generate()
        ss_x = ephemeral.exchange(x_pub)
    except Exception as exc:  # noqa: BLE001
        raise E2EEKeyError(f"invalid public key: {exc}") from exc
    eph_raw = ephemeral.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
    header = MAGIC_V2 + _key_id(pub_raw) + ct_mlkem + eph_raw
    aead = AESGCM(_derive_v2(ss_mlkem, ss_x, header, pub_raw))
    with open(src_path, "rb") as src, open(dst_path, "wb") as dst:
        dst.write(header)
        counter = 0
        block = src.read(_BLOCK)
        while True:
            following = src.read(_BLOCK)
            dst.write(aead.encrypt(_nonce_v2(counter, not following), block, None))
            if not following:
                break
            block, counter = following, counter + 1


def _decrypt_v2(src_path: str, dst_path: str, private_key: str) -> None:
    mlkem_priv, x_priv = _load_private_v2(private_key)
    pub_raw = _raw_of_v2(mlkem_priv, x_priv)
    problem = envelope_problem(src_path)
    if problem:
        raise E2EEDecryptError(problem)
    try:
        with open(src_path, "rb") as src:
            header = src.read(HEADER_LEN)
            if header[_MAGIC_LEN:_MAGIC_LEN + _KEY_ID_LEN] != _key_id(pub_raw):
                raise E2EEDecryptError(
                    "this archive was encrypted to a different key: its key's "
                    f"fingerprint starts {envelope_key_hint(src_path)}")
            ct_mlkem = header[_MAGIC_LEN + _KEY_ID_LEN:HEADER_LEN - _X_LEN]
            eph_raw = header[HEADER_LEN - _X_LEN:]
            try:
                ss_mlkem = mlkem_priv.decapsulate(ct_mlkem)
                ss_x = x_priv.exchange(X25519PublicKey.from_public_bytes(eph_raw))
            except Exception as exc:  # noqa: BLE001
                raise E2EEDecryptError("the envelope header is corrupted") from exc
            aead = AESGCM(_derive_v2(ss_mlkem, ss_x, header, pub_raw))
            with open(dst_path, "wb") as dst:
                counter = 0
                block = src.read(_SEALED)
                while True:
                    following = src.read(_SEALED)
                    # Raises InvalidTag before anything from this chunk is
                    # written.
                    dst.write(aead.decrypt(_nonce_v2(counter, not following), block, None))
                    if not following:
                        break
                    block, counter = following, counter + 1
    except InvalidTag as exc:
        raise E2EEDecryptError(
            "decryption failed — wrong private key or corrupted blob") from exc
    except OSError as exc:
        raise E2EEDecryptError(f"could not read encrypted blob: {exc}") from exc


# v1
def _derive_v1(shared: bytes, eph_pub: bytes, recip_pub: bytes) -> bytes:
    hkdf = HKDF(
        algorithm=hashes.SHA256(),
        length=_KEY_LEN,
        salt=eph_pub + recip_pub,
        info=_HKDF_INFO,
    )
    return hkdf.derive(shared)


def _encrypt_v1(src_path: str, dst_path: str, public_key: str) -> None:
    recipient = _load_public_v1(public_key)
    recip_raw = recipient.public_bytes(Encoding.Raw, PublicFormat.Raw)

    ephemeral = X25519PrivateKey.generate()
    eph_raw = ephemeral.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
    shared = ephemeral.exchange(recipient)
    key = _derive_v1(shared, eph_raw, recip_raw)

    nonce = os.urandom(_NONCE_LEN)
    cipher = Cipher(algorithms.AES(key), modes.GCM(nonce))
    enc = cipher.encryptor()
    with open(src_path, "rb") as src, open(dst_path, "wb") as dst:
        dst.write(MAGIC_V1)
        dst.write(eph_raw)
        dst.write(nonce)
        while True:
            block = src.read(_BLOCK)
            if not block:
                break
            dst.write(enc.update(block))
        dst.write(enc.finalize())
        dst.write(enc.tag)


def _decrypt_v1(src_path: str, dst_path: str, private_key: str) -> None:
    priv = _load_private_v1(private_key)
    recip_raw = priv.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
    try:
        with open(src_path, "rb") as src:
            magic = src.read(_MAGIC_LEN)
            if magic != MAGIC_V1:
                raise E2EEDecryptError("not a TSPEPK01 blob")
            eph_raw = src.read(_X_LEN)
            nonce = src.read(_NONCE_LEN)
            if len(eph_raw) != _X_LEN or len(nonce) != _NONCE_LEN:
                raise E2EEDecryptError("encrypted header truncated")

            src.seek(0, os.SEEK_END)
            end = src.tell()
            header_len = _MAGIC_LEN + _X_LEN + _NONCE_LEN
            tag_start = end - _TAG_LEN
            body_len = tag_start - header_len
            if body_len < 0:
                raise E2EEDecryptError("encrypted blob too short")
            src.seek(tag_start)
            tag = src.read(_TAG_LEN)

            shared = priv.exchange(X25519PublicKey.from_public_bytes(eph_raw))
            key = _derive_v1(shared, eph_raw, recip_raw)
            cipher = Cipher(algorithms.AES(key), modes.GCM(nonce, tag))
            dec = cipher.decryptor()

            src.seek(header_len)
            remaining = body_len
            with open(dst_path, "wb") as dst:
                while remaining > 0:
                    block = src.read(min(_BLOCK, remaining))
                    if not block:
                        break
                    dst.write(dec.update(block))
                    remaining -= len(block)
                dst.write(dec.finalize())
    except InvalidTag as exc:
        raise E2EEDecryptError(
            "decryption failed — wrong private key or corrupted blob") from exc
    except OSError as exc:
        raise E2EEDecryptError(f"could not read encrypted blob: {exc}") from exc
