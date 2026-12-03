"""Signing tool for playbook contracts (L6).

    python scripts/sign_contracts.py keygen --key-id reviewer-1   # once; private key stays in keys/ (gitignored)
    python scripts/sign_contracts.py sign --key-id reviewer-1      # signs every contracts/*.yaml in place

Only the public key (contracts/trusted_keys/<key-id>.pub) is committed. CI and the app only verify.
"""

import argparse
import base64
import sys
from pathlib import Path

import yaml
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from app.security.signing import sign_contract  # noqa: E402

CONTRACTS = ROOT / "contracts"
KEYS = ROOT / "keys"


def keygen(key_id: str) -> None:
    private_path = KEYS / f"{key_id}.pem"
    if private_path.exists():
        sys.exit(f"{private_path} already exists; refusing to overwrite a signing key")
    key = Ed25519PrivateKey.generate()
    KEYS.mkdir(exist_ok=True)
    private_path.write_bytes(key.private_bytes(
        serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
    raw = key.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    (CONTRACTS / "trusted_keys").mkdir(exist_ok=True)
    (CONTRACTS / "trusted_keys" / f"{key_id}.pub").write_text(base64.b64encode(raw).decode() + "\n")
    print(f"private key: {private_path}\npublic key:  contracts/trusted_keys/{key_id}.pub")


def sign(key_id: str) -> None:
    key = serialization.load_pem_private_key((KEYS / f"{key_id}.pem").read_bytes(), password=None)
    for path in sorted(CONTRACTS.glob("*.yaml")):
        signed = sign_contract(yaml.safe_load(path.read_text(encoding="utf-8")), key, key_id)
        path.write_text(yaml.safe_dump(signed, sort_keys=False, allow_unicode=True), encoding="utf-8")
        print(f"signed {path.name}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=["keygen", "sign"])
    parser.add_argument("--key-id", default="reviewer-1")
    args = parser.parse_args()
    keygen(args.key_id) if args.command == "keygen" else sign(args.key_id)
