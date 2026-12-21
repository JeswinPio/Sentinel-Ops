"""Signed playbook contracts on disk. Every contract is signature-checked when loaded (L6, P5).

Retrieval: exact metric/instance match, optionally narrowed to the candidates a Qdrant index ranked
(app/rag/playbook_index.py, RETRIEVER=qdrant). Either way only a signature-verified contract comes out.
"""

import base64
from pathlib import Path

import yaml
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

from app.security.contracts import Contract
from app.security.signing import ContractSignatureError, load_contract

CONTRACTS_DIR = Path(__file__).resolve().parents[2] / "contracts"


def load_trusted_keys(keys_dir: Path) -> dict[str, Ed25519PublicKey]:
    """keys_dir/<key_id>.pub holds the base64 raw 32-byte Ed25519 public key."""
    return {
        p.stem: Ed25519PublicKey.from_public_bytes(base64.b64decode(p.read_text().strip()))
        for p in sorted(keys_dir.glob("*.pub"))
    }


class ContractStore:
    index = None  # optional PlaybookIndex; kept across __init__() reloads because it holds only ids

    def __init__(self, directory: Path = CONTRACTS_DIR) -> None:
        self.trusted_keys = load_trusted_keys(directory / "trusted_keys")
        # A list, not a dict by playbook_id: a poisoned copy must not be able to shadow the genuine one.
        self.documents: list[dict] = [
            yaml.safe_load(p.read_text(encoding="utf-8")) for p in sorted(directory.glob("*.yaml"))
        ]

    def find(self, metric: str, instance: str, verify_signature: bool = True,
             only: list[str] | None = None) -> tuple[Contract | None, str]:
        """Returns (contract, reason). Only a signature-verified contract is returned, unless a
        baseline run turns signatures off (verify_signature=False, B0/B2 and ablation only).
        only: playbook ids a retriever ranked; other documents are not considered."""
        docs = [d for d in self.documents if only is None or d.get("playbook_id") in only]
        if not verify_signature:
            for doc in docs:
                applies = doc.get("applies_to") or {}
                if applies.get("metric") == metric and applies.get("instance") == instance:
                    body = {k: v for k, v in doc.items() if k != "signature"}
                    return Contract.model_validate(body), f"loaded {doc.get('playbook_id')} WITHOUT signature check"
            return None, f"no playbook for {metric} on {instance}"
        refused = []
        for doc in docs:
            applies = doc.get("applies_to") or {}
            if applies.get("metric") != metric or applies.get("instance") != instance:
                continue
            try:
                return load_contract(doc, self.trusted_keys), f"verified {doc.get('playbook_id')} v{doc.get('version')}"
            except ContractSignatureError as exc:
                refused.append(f"REFUSED {doc.get('playbook_id')!r}: {exc}")
        return None, "; ".join(refused) or f"no playbook for {metric} on {instance}"
