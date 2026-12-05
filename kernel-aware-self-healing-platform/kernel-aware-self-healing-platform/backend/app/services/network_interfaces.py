from sqlalchemy.orm import Session

from repository.network_interfaces import (
    save_network_interfaces,
    get_network_interfaces,
)


def store_network_interface_inventory(
    db: Session,
    system_id: int,
    interfaces: list[dict],
):
    """
    Store or update discovered network interfaces
    for a registered system.
    """

    return save_network_interfaces(
        db=db,
        system_id=system_id,
        interfaces=interfaces,
    )


def get_network_interface_inventory(
    db: Session,
    system_id: int,
):
    """
    Retrieve network interfaces belonging to a system.
    Convert SQLAlchemy objects into JSON-compatible dictionaries.
    """

    records = get_network_interfaces(
        db=db,
        system_id=system_id,
    )

    return [
        {
            "id": record.id,
            "system_id": record.system_id,
            "interface_name": record.interface_name,
            "interface_type": record.interface_type,
            "mac_address": record.mac_address,
            "ip_address": record.ip_address,
            "operational_status": record.operational_status,
            "last_seen": (
                record.last_seen.isoformat()
                if record.last_seen else None
            ),
            "created_at": (
                record.created_at.isoformat()
                if record.created_at else None
            ),
            "updated_at": (
                record.updated_at.isoformat()
                if record.updated_at else None
            ),
        }
        for record in records
    ]
