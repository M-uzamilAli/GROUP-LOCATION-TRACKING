"""The four tables. The reasons behind the rules are in docs/decisions.md."""

from datetime import datetime

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    Double,
    ForeignKey,
    Identity,
    Index,
    MetaData,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    metadata = MetaData(
        naming_convention={
            "pk": "pk_%(table_name)s",
            "fk": "fk_%(table_name)s_%(column_0_name)s",
            "uq": "uq_%(table_name)s_%(column_0_N_name)s",
            "ck": "ck_%(table_name)s_%(constraint_name)s",
        }
    )
    type_annotation_map = {
        int: BigInteger,
        str: Text,
        float: Double,
        datetime: DateTime(timezone=True),
    }


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Identity(always=True), primary_key=True)
    name: Mapped[str]
    email: Mapped[str]
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())

    memberships: Mapped[list["GroupMember"]] = relationship(
        back_populates="user", cascade="all, delete-orphan", passive_deletes=True
    )

    # Ali@x.com and ali@x.com are the same account.
    __table_args__ = (Index("uq_users_email_lower", text("lower(email)"), unique=True),)


class Group(Base):
    __tablename__ = "groups"

    id: Mapped[int] = mapped_column(Identity(always=True), primary_key=True)
    name: Mapped[str]
    # History only. Who is in charge comes from GroupMember.role.
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())

    members: Mapped[list["GroupMember"]] = relationship(
        back_populates="group", cascade="all, delete-orphan", passive_deletes=True
    )


class GroupMember(Base):
    """One person in one group. Privacy is decided here, separately for each group."""

    __tablename__ = "group_members"

    id: Mapped[int] = mapped_column(Identity(always=True), primary_key=True)
    group_id: Mapped[int] = mapped_column(ForeignKey("groups.id", ondelete="CASCADE"))
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    role: Mapped[str] = mapped_column(server_default="member")
    status: Mapped[str] = mapped_column(server_default="pending")
    # Off until the person accepts the invite. Accepting turns it on.
    location_sharing_enabled: Mapped[bool] = mapped_column(server_default=text("false"))
    joined_at: Mapped[datetime | None]

    user: Mapped[User] = relationship(back_populates="memberships")
    group: Mapped[Group] = relationship(back_populates="members")
    latest_location: Mapped["LatestLocation | None"] = relationship(
        back_populates="membership", cascade="all, delete-orphan", passive_deletes=True
    )

    __table_args__ = (
        UniqueConstraint("group_id", "user_id"),
        CheckConstraint("role IN ('owner', 'admin', 'member')", name="role_valid"),
        CheckConstraint("status IN ('pending', 'active', 'removed')", name="status_valid"),
        CheckConstraint(
            "status = 'active' OR NOT location_sharing_enabled",
            name="sharing_only_when_active",
        ),
        CheckConstraint(
            "(status <> 'pending' OR joined_at IS NULL)"
            " AND (status <> 'active' OR joined_at IS NOT NULL)",
            name="joined_at_matches_status",
        ),
        # The unique constraint above starts with group_id, so it cannot answer
        # "which groups is this user in?" quickly. Every location update asks that.
        Index("ix_group_members_user_id", "user_id"),
        Index(
            "uq_group_members_one_owner",
            "group_id",
            unique=True,
            postgresql_where=text("role = 'owner' AND status <> 'removed'"),
        ),
    )


class LatestLocation(Base):
    """The last known location for one membership. Never more than one row each."""

    __tablename__ = "latest_locations"

    group_member_id: Mapped[int] = mapped_column(
        ForeignKey("group_members.id", ondelete="CASCADE"),
        primary_key=True,
        autoincrement=False,
    )
    latitude: Mapped[float]
    longitude: Mapped[float]
    accuracy: Mapped[float]  # metres
    captured_at: Mapped[datetime]  # the device's clock
    received_at: Mapped[datetime] = mapped_column(server_default=func.now())  # our clock

    membership: Mapped[GroupMember] = relationship(back_populates="latest_location")

    __table_args__ = (
        CheckConstraint("latitude BETWEEN -90 AND 90", name="latitude_valid"),
        CheckConstraint("longitude BETWEEN -180 AND 180", name="longitude_valid"),
        CheckConstraint(
            "accuracy >= 0 AND accuracy < 'infinity'::float8", name="accuracy_valid"
        ),
    )
