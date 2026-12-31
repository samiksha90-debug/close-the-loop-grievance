"""Immutable SHA-256 hash-chain audit log (tamper-evident blockchain ledger)."""

from __future__ import annotations

import hashlib
import hmac
import json
from datetime import datetime, timezone
from typing import Any

from sqlalchemy.orm import Session

from config.config import settings
from database.models import AuditLog

GENESIS_HASH = "0" * 64


def compute_block_hash(
    block_index: int,
    action: str,
    payload_json: str,
    prev_hash: str,
    created_at_iso: str,
    grievance_id: int | None = None,
    actor_user_id: int | None = None,
) -> str:
    """Compute the canonical SHA-256 hash for an audit log block."""
    raw = "|".join(
        [
            str(block_index),
            str(grievance_id if grievance_id is not None else ""),
            str(actor_user_id if actor_user_id is not None else ""),
            action,
            payload_json,
            prev_hash,
            created_at_iso,
        ]
    )
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def append_audit_block(
    db: Session,
    action: str,
    payload: dict[str, Any],
    grievance_id: int | None = None,
    actor_user_id: int | None = None,
    commit: bool = False,
) -> AuditLog:
    """Append a new hash-chained block to the audit_logs table."""
    last = db.query(AuditLog).order_by(AuditLog.block_index.desc()).first()
    next_index = (last.block_index + 1) if last else 1
    prev_hash = last.curr_hash if last else GENESIS_HASH

    created_at = datetime.now(timezone.utc).replace(microsecond=0)
    created_at_iso = created_at.isoformat()
    payload_json = json.dumps(payload, sort_keys=True, default=str)

    curr_hash = compute_block_hash(
        block_index=next_index,
        action=action,
        payload_json=payload_json,
        prev_hash=prev_hash,
        created_at_iso=created_at_iso,
        grievance_id=grievance_id,
        actor_user_id=actor_user_id,
    )

    block = AuditLog(
        block_index=next_index,
        grievance_id=grievance_id,
        actor_user_id=actor_user_id,
        action=action,
        payload_json=payload_json,
        prev_hash=prev_hash,
        curr_hash=curr_hash,
        created_at=created_at,
    )
    db.add(block)
    if commit:
        db.commit()
        db.refresh(block)
    else:
        db.flush()
    return block


def verify_chain(db: Session) -> dict[str, Any]:
    """Verify the entire SHA-256 hash chain from genesis to latest block."""
    blocks = db.query(AuditLog).order_by(AuditLog.block_index.asc()).all()
    if not blocks:
        return {
            "valid": True,
            "total_blocks": 0,
            "verified_blocks": 0,
            "broken_at_block": None,
            "reason": None,
        }

    expected_prev = GENESIS_HASH
    verified = 0

    for block in blocks:
        created_at = block.created_at
        if created_at.tzinfo is None:
            created_at = created_at.replace(tzinfo=timezone.utc)
        created_at_iso = created_at.replace(microsecond=0).isoformat()

        if block.prev_hash != expected_prev:
            return {
                "valid": False,
                "total_blocks": len(blocks),
                "verified_blocks": verified,
                "broken_at_block": block.block_index,
                "reason": "prev_hash mismatch with parent block curr_hash",
            }

        recomputed = compute_block_hash(
            block_index=block.block_index,
            action=block.action,
            payload_json=block.payload_json,
            prev_hash=block.prev_hash,
            created_at_iso=created_at_iso,
            grievance_id=block.grievance_id,
            actor_user_id=block.actor_user_id,
        )
        if block.curr_hash != recomputed:
            return {
                "valid": False,
                "total_blocks": len(blocks),
                "verified_blocks": verified,
                "broken_at_block": block.block_index,
                "reason": "Block payload or metadata was altered (curr_hash mismatch)",
            }

        expected_prev = block.curr_hash
        verified += 1

    return {
        "valid": True,
        "total_blocks": len(blocks),
        "verified_blocks": verified,
        "broken_at_block": None,
        "reason": None,
    }


def serialize_audit_block(block: AuditLog) -> dict[str, Any]:
    try:
        payload = json.loads(block.payload_json)
    except json.JSONDecodeError:
        payload = {"raw": block.payload_json}

    created_at = block.created_at
    if created_at and created_at.tzinfo is None:
        created_at = created_at.replace(tzinfo=timezone.utc)

    return {
        "id": block.id,
        "block_index": block.block_index,
        "grievance_id": block.grievance_id,
        "actor_user_id": block.actor_user_id,
        "action": block.action,
        "payload": payload,
        "prev_hash": block.prev_hash,
        "curr_hash": block.curr_hash,
        "created_at": created_at.isoformat() if created_at else None,
    }


def compute_chain_anchor_hmac(latest_hash: str, total_blocks: int) -> str:
    """Compute an HMAC-SHA256 anchor signature over the chain tip and block count."""
    msg = f"{total_blocks}|{latest_hash}".encode("utf-8")
    key = settings.AUDIT_HMAC_SECRET.encode("utf-8")
    return hmac.new(key, msg, hashlib.sha256).hexdigest()


def export_chain_proof(db: Session) -> dict[str, Any]:
    """Export an integrity proof snapshot for external auditing or archival."""
    check = verify_chain(db)
    last = db.query(AuditLog).order_by(AuditLog.block_index.desc()).first()
    tip_hash = last.curr_hash if last else GENESIS_HASH
    return {
        "exported_at": datetime.now(timezone.utc).isoformat(),
        "integrity": check,
        "tip_block_index": last.block_index if last else 0,
        "tip_hash": tip_hash,
        "hmac_anchor": compute_chain_anchor_hmac(tip_hash, check["total_blocks"]),
    }
