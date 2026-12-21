"""Blockchain ledger (LEDGER=anvil): 2-of-3 operator approval for risky fixes and audit-chain anchors.

The rules live in lab/ledger/SentinelLedger.sol on a local Ethereum chain (Anvil, in the Docker lab). This module
speaks plain JSON-RPC: the compiled contract ships its function selectors, so no web3 library is needed.
shortcut: Anvil's unlocked test accounts let this server send each operator's transaction; in production every
operator signs in their own wallet and the server only reads the contract.
"""

import hashlib
import json
from functools import lru_cache
from pathlib import Path

import httpx

from app.config import PROJECT_ROOT, get_settings

ARTIFACT = PROJECT_ROOT / "lab" / "ledger" / "SentinelLedger.json"


class LedgerError(RuntimeError):
    """The contract refused the call (not an operator, already approved, seq not increasing ...)."""


class LedgerUnavailable(LedgerError):
    """The chain could not be reached."""


def _word(value: int | str) -> str:
    """One 32-byte ABI word: uint256 as a number, address/bytes32 as hex (addresses are left-padded)."""
    return f"{value:064x}" if isinstance(value, int) else value.removeprefix("0x").lower().rjust(64, "0")


def request_id(incident_id: str) -> str:
    """The on-chain key of an incident's approval request."""
    return hashlib.sha256(incident_id.encode()).hexdigest()


class Ledger:
    def __init__(self, url: str, address_file: Path) -> None:
        self.url = url
        self.http = httpx.Client(timeout=5)  # one pooled client: a fresh httpx.post costs ~1 s on Windows
        artifact = json.loads(ARTIFACT.read_text(encoding="utf-8"))
        self.selectors, self.bytecode = artifact["selectors"], artifact["bytecode"]
        accounts = self._rpc("eth_accounts", [])
        self.recorder, self.operators = accounts[0], accounts[1:4]
        self.address = self._existing(address_file) or self._deploy(address_file)
        self.threshold = int(self._call("THRESHOLD()"), 16)

    def _rpc(self, method: str, params: list):
        try:
            reply = self.http.post(self.url, json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).json()
        except (httpx.HTTPError, ValueError) as exc:
            raise LedgerUnavailable(f"blockchain unreachable at {self.url}") from exc
        if "error" in reply:
            raise LedgerError(reply["error"].get("message", "rejected by the contract"))
        return reply["result"]

    def _data(self, signature: str, *args) -> str:
        return "0x" + self.selectors[signature] + "".join(_word(a) for a in args)

    def _send(self, sender: str, data: str, to: str | None = None) -> dict:
        tx = {"from": sender, "data": data, **({"to": to} if to else {})}
        if to:
            self._rpc("eth_call", [tx, "latest"])  # dry run first: a refusal raises with the contract's own reason
        tx_hash = self._rpc("eth_sendTransaction", [tx])
        receipt = self._rpc("eth_getTransactionReceipt", [tx_hash])  # Anvil mines each transaction at once
        if not receipt or receipt.get("status") != "0x1":
            raise LedgerError(f"transaction {tx_hash} failed")
        return receipt

    def _call(self, signature: str, *args) -> str:
        return self._rpc("eth_call", [{"to": self.address, "data": self._data(signature, *args)}, "latest"])[2:]

    def _existing(self, address_file: Path) -> str | None:
        address = address_file.read_text(encoding="utf-8").strip() if address_file.exists() else ""
        return address if address and self._rpc("eth_getCode", [address, "latest"]) not in ("0x", "0x0") else None

    def _deploy(self, address_file: Path) -> str:
        data = "0x" + self.bytecode + "".join(_word(a) for a in (*self.operators, self.recorder))
        address = self._send(self.recorder, data)["contractAddress"]
        address_file.write_text(address, encoding="utf-8")
        return address

    def _operator(self, n: int) -> str:
        if not 1 <= n <= len(self.operators):
            raise LedgerError(f"operator must be 1 to {len(self.operators)}")
        return self.operators[n - 1]

    def approve(self, incident_id: str, operator: int) -> str:
        return self._send(self._operator(operator), self._data("approve(bytes32)", request_id(incident_id)), self.address)["transactionHash"]

    def deny(self, incident_id: str, operator: int) -> str:
        return self._send(self._operator(operator), self._data("deny(bytes32)", request_id(incident_id)), self.address)["transactionHash"]

    def approved_by(self, incident_id: str) -> list[int]:
        rid = request_id(incident_id)
        return [n for n, op in enumerate(self.operators, 1) if int(self._call("approvedBy(bytes32,address)", rid, op), 16)]

    def is_approved(self, incident_id: str) -> bool:
        return bool(int(self._call("isApproved(bytes32)", request_id(incident_id)), 16))

    def anchor(self, seq: int, head_hash: str) -> str | None:
        """Records a head on the chain; None when this seq (or a later one) is already there."""
        count = int(self._call("anchorCount()"), 16)
        if count and int(self._call("anchoredSeqs(uint256)", count - 1), 16) >= seq:
            return None
        return self._send(self.recorder, self._data("anchor(uint256,bytes32)", seq, head_hash), self.address)["transactionHash"]

    def anchors(self) -> list[dict]:
        """Every head recorded on the chain, as {"seq", "hash"}, the same shape as the anchor file."""
        out = []
        for i in range(int(self._call("anchorCount()"), 16)):
            seq = int(self._call("anchoredSeqs(uint256)", i), 16)
            out.append({"seq": seq, "hash": self._call("anchors(uint256)", seq)})
        return out


@lru_cache
def _connect(url: str, address_file: str) -> Ledger:
    return Ledger(url, Path(address_file))


def get_ledger() -> Ledger | None:
    """None when LEDGER=off. Raises LedgerUnavailable when it is on but the chain is down (not cached, so it retries)."""
    s = get_settings()
    return _connect(s.ledger_url, str(s.ledger_address_file)) if s.ledger == "anvil" else None
