"""Checks that the database itself refuses bad data, whatever the backend code does."""

from datetime import UTC, datetime

import pytest
from alembic import command
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from app.models import Group, GroupMember, LatestLocation, User

NOW = datetime(2026, 12, 26, 12, 0, tzinfo=UTC)


@pytest.fixture
def ali(db):
    user = User(name="Ali", email="ali@example.test")
    db.add(user)
    db.flush()
    return user


@pytest.fixture
def sara(db):
    user = User(name="Sara", email="sara@example.test")
    db.add(user)
    db.flush()
    return user


@pytest.fixture
def group(db, ali):
    group = Group(name="Family", created_by=ali.id)
    db.add(group)
    db.flush()
    return group


def active(user, group, **changes):
    values = {"status": "active", "location_sharing_enabled": True, "joined_at": NOW}
    return GroupMember(user_id=user.id, group_id=group.id, **(values | changes))


def location(member, **changes):
    values = {"latitude": 24.8607, "longitude": 67.0011, "accuracy": 8, "captured_at": NOW}
    return LatestLocation(group_member_id=member.id, **(values | changes))


def assert_refused(db, row, rule):
    db.add(row)
    with pytest.raises(IntegrityError) as error:
        db.flush()
    assert error.value.orig.diag.constraint_name == rule


def count(db, model):
    return db.scalar(select(func.count()).select_from(model))


def test_models_match_the_migrations(engine, alembic_config):
    command.check(alembic_config)


# Sharing and invites


def test_an_invited_person_starts_pending_and_not_sharing(db, sara, group):
    member = GroupMember(user_id=sara.id, group_id=group.id)
    db.add(member)
    db.flush()
    db.refresh(member)
    assert (member.status, member.role) == ("pending", "member")
    assert member.location_sharing_enabled is False
    assert member.joined_at is None


def test_accepting_an_invite_can_turn_sharing_on(db, sara, group):
    member = GroupMember(user_id=sara.id, group_id=group.id)
    db.add(member)
    db.flush()
    member.status, member.joined_at, member.location_sharing_enabled = "active", NOW, True
    db.flush()


@pytest.mark.parametrize(("status", "joined_at"), [("pending", None), ("removed", NOW)])
def test_only_active_members_can_share(db, sara, group, status, joined_at):
    member = active(sara, group, status=status, joined_at=joined_at)
    assert_refused(db, member, "ck_group_members_sharing_only_when_active")


def test_removing_a_member_must_also_turn_sharing_off(db, sara, group):
    member = active(sara, group)
    db.add(member)
    db.flush()
    member.status = "removed"
    assert_refused(db, member, "ck_group_members_sharing_only_when_active")


def test_sharing_is_separate_for_each_group(db, ali, group):
    other = Group(name="Work", created_by=ali.id)
    db.add(other)
    db.flush()
    db.add_all([active(ali, group), active(ali, other, location_sharing_enabled=False)])
    db.flush()
    sharing = {m.group.name: m.location_sharing_enabled for m in ali.memberships}
    assert sharing == {"Family": True, "Work": False}


# Membership rules


def test_a_person_is_in_a_group_only_once(db, sara, group):
    db.add(active(sara, group))
    db.flush()
    assert_refused(db, active(sara, group), "uq_group_members_group_id_user_id")


def test_a_group_has_only_one_owner(db, ali, sara, group):
    db.add(active(ali, group, role="owner"))
    db.flush()
    assert_refused(db, active(sara, group, role="owner"), "uq_group_members_one_owner")


@pytest.mark.parametrize(
    ("changes", "rule"),
    [
        ({"role": "boss"}, "role_valid"),
        ({"status": "maybe", "location_sharing_enabled": False}, "status_valid"),
        ({"joined_at": None}, "joined_at_matches_status"),
        (
            {"status": "pending", "location_sharing_enabled": False},
            "joined_at_matches_status",
        ),
    ],
)
def test_invalid_memberships_are_refused(db, sara, group, changes, rule):
    assert_refused(db, active(sara, group, **changes), f"ck_group_members_{rule}")


def test_emails_ignore_upper_and_lower_case(db, ali):
    assert_refused(db, User(name="Copy", email="ALI@Example.test"), "uq_users_email_lower")


# Locations


def test_a_membership_has_only_one_latest_location(db, ali, group):
    member = active(ali, group)
    db.add(member)
    db.flush()
    db.add(location(member))
    db.flush()
    second = location(member)
    db.expunge_all()
    assert_refused(db, second, "pk_latest_locations")


@pytest.mark.parametrize(
    ("changes", "rule"),
    [
        ({"latitude": 90.1}, "latitude_valid"),
        ({"latitude": float("nan")}, "latitude_valid"),
        ({"longitude": -180.1}, "longitude_valid"),
        ({"accuracy": -1}, "accuracy_valid"),
        ({"accuracy": float("nan")}, "accuracy_valid"),
        ({"accuracy": float("inf")}, "accuracy_valid"),
    ],
)
def test_impossible_locations_are_refused(db, ali, group, changes, rule):
    member = active(ali, group)
    db.add(member)
    db.flush()
    assert_refused(db, location(member, **changes), f"ck_latest_locations_{rule}")


# Deleting


def test_deleting_a_group_deletes_its_memberships_and_locations(db, ali, group):
    member = active(ali, group)
    db.add(member)
    db.flush()
    db.add(location(member))
    db.flush()
    db.delete(group)
    db.flush()
    assert count(db, GroupMember) == 0
    assert count(db, LatestLocation) == 0
    assert count(db, User) == 1


def test_a_user_who_created_a_group_cannot_be_deleted(db, ali, group):
    db.delete(ali)
    with pytest.raises(IntegrityError) as error:
        db.flush()
    assert error.value.orig.diag.constraint_name == "fk_groups_created_by"
