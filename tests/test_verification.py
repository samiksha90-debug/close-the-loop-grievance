"""Evidence storage isolation, checksum verification, and uploader authorization tests."""

from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock
from uuid import uuid4

import pytest

from backend.evidence.storage import LocalFilesystemStorage
from backend.evidence.verification import download_evidence, upload_evidence
from backend.exceptions import AuthorizationError, ValidationError
from config.config import Settings
from database.database import ActorContext


def test_local_storage_saves_with_uuid_and_blocks_traversal(tmp_path: Path) -> None:
    store = LocalFilesystemStorage(tmp_path)
    key, checksum = store.save(b"evidence-bytes", extension=".pdf")
    assert key.endswith(".pdf")
    assert len(checksum) == 64
    assert store.read(key) == b"evidence-bytes"

    with pytest.raises(ValidationError, match="Invalid storage key"):
        store.read("../secret.txt")


def test_upload_evidence_rejects_non_owner_citizen(tmp_path: Path) -> None:
    owner_id, attacker_id = uuid4(), uuid4()
    grievance = SimpleNamespace(
        grievance_id=uuid4(), citizen_id=owner_id, department_id=uuid4()
    )
    session = MagicMock()
    session.get.return_value = grievance

    with pytest.raises(AuthorizationError, match="own grievances"):
        upload_evidence(
            session,
            actor=ActorContext(actor_type="CITIZEN", actor_id=attacker_id, role="CITIZEN"),
            grievance_id=grievance.grievance_id,
            original_filename="photo.png",
            mime_type="image/png",
            content=b"pngdata",
            storage=LocalFilesystemStorage(tmp_path),
            settings=Settings(),
        )


def test_download_evidence_detects_sha256_tampering(tmp_path: Path) -> None:
    store = LocalFilesystemStorage(tmp_path)
    key, _ = store.save(b"original-bytes", extension=".txt")
    citizen_id = uuid4()
    grievance = SimpleNamespace(grievance_id=uuid4(), citizen_id=citizen_id, department_id=uuid4())
    record = SimpleNamespace(
        evidence_id=uuid4(),
        grievance_id=grievance.grievance_id,
        storage_key=key,
        sha256_checksum="0" * 64,
        deleted_at=None,
    )
    session = MagicMock()
    session.get.side_effect = [record, grievance]

    with pytest.raises(ValidationError, match="SHA-256 mismatch"):
        download_evidence(
            session,
            actor=ActorContext(actor_type="CITIZEN", actor_id=citizen_id, role="CITIZEN"),
            evidence_id=record.evidence_id,
            storage=store,
        )
