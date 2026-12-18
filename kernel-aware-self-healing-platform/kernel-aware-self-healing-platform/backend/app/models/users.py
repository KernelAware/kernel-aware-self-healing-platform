from sqlalchemy import BigInteger, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from database.connection import Base


class User(Base):
    __tablename__ = "users"
    __table_args__ = (
        UniqueConstraint("email", name="uq_users_email"),
    )

    user_id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True,
    )
    operator_name: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )
    operator_role: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        default="administrator",
        server_default="administrator",
    )
    email: Mapped[str] = mapped_column(
        String(320),
        nullable=False,
    )
    operator_key_hash: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )
    system_id: Mapped[int] = mapped_column(
        BigInteger,
        nullable=False,
        index=True,
    )
