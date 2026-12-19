from datetime import datetime

from sqlalchemy import (
    BigInteger,
    String,
    TIMESTAMP,
    ForeignKey,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from database.connection import Base
from models.user_rules.systems import System


class NetworkInterface(Base):
    __tablename__ = "network_interfaces"

    __table_args__ = (
        UniqueConstraint(
            "system_id",
            "interface_name",
            name="uq_network_interfaces_system_interface",
        ),
    )

    id: Mapped[int] = mapped_column(
        BigInteger,
        primary_key=True,
        autoincrement=True,
    )

    system_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("systems.id"),
        nullable=False,
    )

    interface_name: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    interface_type: Mapped[str | None] = mapped_column(
        String(50),
        nullable=True,
    )

    mac_address: Mapped[str | None] = mapped_column(
        String(17),
        nullable=True,
    )

    ip_address: Mapped[str | None] = mapped_column(
        String(45),
        nullable=True,
    )

    operational_status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        server_default="UNKNOWN",
    )

    last_seen: Mapped[datetime | None] = mapped_column(
        TIMESTAMP,
        nullable=True,
    )

    created_at: Mapped[datetime | None] = mapped_column(
        TIMESTAMP,
        server_default=func.current_timestamp(),
    )

    updated_at: Mapped[datetime | None] = mapped_column(
        TIMESTAMP,
        server_default=func.current_timestamp(),
        onupdate=func.current_timestamp(),
    )