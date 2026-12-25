"""Simulated incompatible third-party legacy bank SDK (Adaptee for GoF Adapter)."""

from __future__ import annotations

from uuid import uuid4


class LegacyBankSDK:
    """Deliberately incompatible legacy interface using minor-unit ints and response codes."""

    def make_tx(self, amount_minor: int, ref_code: str) -> dict[str, str]:
        if ref_code.startswith("DECLINE") or amount_minor > 50_000_000:
            return {"rc": "51", "err": "INSUFFICIENT_FUNDS"}
        return {"rc": "00", "auth_id": f"LEG-{uuid4().hex[:10].upper()}"}

    def reverse_tx(self, auth_id: str, amount_minor: int) -> dict[str, str]:
        if not auth_id.startswith("LEG-"):
            return {"rc": "12", "err": "INVALID_AUTH_ID"}
        return {"rc": "00", "rev_id": f"REV-{auth_id}"}
