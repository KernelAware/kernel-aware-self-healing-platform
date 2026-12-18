from sqlalchemy import ForeignKey, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from database.connection import Base


class UserSystem(Base):
    """Links an operator to a system they are allowed to access."""

    __tablename__ = "user_systems"
    __table_args__ = (
        UniqueConstraint("user_id", "system_id", name="uq_user_systems_user_system"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.user_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    system_id: Mapped[int] = mapped_column(
        ForeignKey("systems.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
