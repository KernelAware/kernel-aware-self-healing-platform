from datetime import datetime, timezone
from sqlalchemy.orm import Session
from models.network_interfaces import NetworkInterface


def _validate_optional_string(value, field, max_length):
    """Validate optional string fields."""

    if value is None:
        return None

    value = str(value).strip()

    if not value:
        return None

    if len(value) > max_length:
        raise ValueError(
            f"{field} exceeds the maximum length of {max_length}"
        )

    return value


def save_network_interfaces(
    db: Session,
    system_id: int,
    interfaces: list[dict],
):
    """
    Insert newly discovered interfaces or update existing
    interfaces belonging to a registered system.
    """

    if isinstance(system_id, bool) or not isinstance(system_id, int):
        raise ValueError("Invalid system_id")

    if system_id <= 0:
        raise ValueError("system_id must be greater than zero")

    if not isinstance(interfaces, list):
        raise ValueError("Interfaces must be provided as a list")

    now = datetime.now(timezone.utc).replace(tzinfo=None)

    try:
        existing_records = (
            db.query(NetworkInterface)
            .filter(NetworkInterface.system_id == system_id)
            .all()
        )

        existing_by_name = {
            record.interface_name: record
            for record in existing_records
        }

        received_names = set()

        for interface in interfaces:

            if not isinstance(interface, dict):
                raise ValueError("Each interface must be an object")

            interface_name = _validate_optional_string(
                interface.get("interface_name"),
                "interface_name",
                100,
            )

            if interface_name is None:
                raise ValueError("Interface name is required")

            if interface_name == "lo":
                raise ValueError("Loopback interface is not supported")

            if interface_name in received_names:
                raise ValueError(
                    f"Duplicate interface received: {interface_name}"
                )

            received_names.add(interface_name)

            interface_type = _validate_optional_string(
                interface.get("interface_type"),
                "interface_type",
                50,
            )

            mac_address = _validate_optional_string(
                interface.get("mac_address"),
                "mac_address",
                17,
            )

            ip_address = _validate_optional_string(
                interface.get("ip_address"),
                "ip_address",
                45,
            )

            operational_status = str(
                interface.get("operational_status", "UNKNOWN")
            ).upper()

            if operational_status not in {"UP", "DOWN", "UNKNOWN"}:
                raise ValueError(
                    f"Invalid operational status: {operational_status}"
                )

            record = existing_by_name.get(interface_name)

            if record is None:

                record = NetworkInterface(
                    system_id=system_id,
                    interface_name=interface_name,
                )

                db.add(record)
                existing_by_name[interface_name] = record

            record.interface_type = interface_type
            record.mac_address = mac_address
            record.ip_address = ip_address
            record.operational_status = operational_status
            record.last_seen = now
            record.updated_at = now

        db.commit()

        return get_network_interfaces(db, system_id)

    except Exception:
        db.rollback()
        raise


def get_network_interfaces(
    db: Session,
    system_id: int,
):
    """
    Retrieve all known network interfaces for a registered system.
    """

    return (
        db.query(NetworkInterface)
        .filter(NetworkInterface.system_id == system_id)
        .order_by(NetworkInterface.interface_name.asc())
        .all()
    )
