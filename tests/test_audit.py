"""Tests for SHA-256 hash-chain audit ledger integrity."""

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.audit.audit_log import append_audit_block, verify_chain
from database.database import Base
from database.models import AuditLog


def _make_session():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    return sessionmaker(bind=engine)()


def test_audit_chain_valid_and_detects_tampering():
    db = _make_session()
    try:
        append_audit_block(db, "grievance_registered", {"tracking_id": "CLT-2026-1001"}, commit=True)
        append_audit_block(db, "status_changed", {"to_status": "in_progress"}, commit=True)
        append_audit_block(db, "citizen_confirmed_yes", {"confirmed": True}, commit=True)

        result = verify_chain(db)
        assert result["valid"] is True
        assert result["total_blocks"] == 3
        assert result["verified_blocks"] == 3

        # Tamper with block 2
        block2 = db.query(AuditLog).filter(AuditLog.block_index == 2).first()
        block2.payload_json = '{"to_status": "rejected"}'
        db.commit()

        tampered = verify_chain(db)
        assert tampered["valid"] is False
        assert tampered["broken_at_block"] == 2
    finally:
        db.close()
