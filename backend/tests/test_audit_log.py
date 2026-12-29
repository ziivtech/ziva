import uuid

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from app.audit import ActorType, first_broken_entry_id, record


def test_entries_are_chained_by_hash(db_session: Session) -> None:
    first = record(db_session, actor_type=ActorType.SYSTEM, action="test.first")
    second = record(
        db_session,
        actor_type=ActorType.USER,
        actor_id="ceo",
        project_id=uuid.uuid4(),
        action="test.second",
        subject_type="project",
        subject_id="p1",
        details={"name": "Fees reminder"},
    )

    assert len(first.hash) == 64
    assert second.prev_hash == first.hash
    assert second.id > first.id
    assert first_broken_entry_id(db_session) is None


def test_caller_cannot_set_id_time_or_hashes(db_session: Session) -> None:
    db_session.execute(
        text(
            "INSERT INTO audit_log (id, occurred_at, actor_type, action, prev_hash, hash) "
            "VALUES (-1, '2000-01-01', 'system', 'test.forged', 'x', 'y')"
        )
    )
    row = db_session.execute(
        text("SELECT id, occurred_at, prev_hash, hash FROM audit_log WHERE action = 'test.forged'")
    ).one()

    assert row.id > 0
    assert row.occurred_at.year > 2000
    assert row.hash != "y"
    assert first_broken_entry_id(db_session) is None


@pytest.mark.parametrize(
    "statement",
    [
        "UPDATE audit_log SET action = 'test.changed'",
        "DELETE FROM audit_log",
        "TRUNCATE audit_log",
    ],
)
def test_entries_cannot_be_changed_or_removed(db_session: Session, statement: str) -> None:
    record(db_session, actor_type=ActorType.SYSTEM, action="test.keep")

    with pytest.raises(DBAPIError, match="append-only"), db_session.begin_nested():
        db_session.execute(text(statement))

    remaining = db_session.execute(
        text("SELECT count(*) FROM audit_log WHERE action = 'test.keep'")
    ).scalar_one()
    assert remaining == 1


def test_tampering_is_detected(db_session: Session) -> None:
    record(db_session, actor_type=ActorType.SYSTEM, action="test.one")
    target = record(db_session, actor_type=ActorType.SYSTEM, action="test.two")
    record(db_session, actor_type=ActorType.SYSTEM, action="test.three")

    # Simulate someone with database owner rights bypassing the protection.
    db_session.execute(text("ALTER TABLE audit_log DISABLE TRIGGER audit_log_no_update_or_delete"))
    db_session.execute(
        text("UPDATE audit_log SET details = '{\"edited\": true}' WHERE id = :id"),
        {"id": target.id},
    )
    db_session.execute(text("ALTER TABLE audit_log ENABLE TRIGGER audit_log_no_update_or_delete"))

    assert first_broken_entry_id(db_session) == target.id
