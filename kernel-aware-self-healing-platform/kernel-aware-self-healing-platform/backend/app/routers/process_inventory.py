from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from database.connection import get_db
from services.network_interfaces import (
    store_network_interface_inventory,
    get_network_interface_inventory,
)

from services.process_inventory import (store_process_inventory , get_process_inventory , store_service_inventory , get_service_inventory)

router = APIRouter()

@router.post("/processes_inventory")
async def put_process_inventory(data: dict):

    store_process_inventory(
        data["system_id"],
        data["processes"]
    )

    return {"status": "success"}

@router.get("/processes_inventory/{system_id}")
async def get_process_inventory_endpoint(system_id: int):

    processes = get_process_inventory(system_id)

    return {
        "system_id": system_id,
        "processes": processes
    }

@router.post("/services_inventory")
async def put_service_inventory(data: dict):

    store_service_inventory(
        data["system_id"],
        data["services"]
    )

    return {"status": "success"}


@router.get("/services_inventory/{system_id}")
async def get_service_inventory_endpoint(system_id: int):

    services = get_service_inventory(system_id)

    return {
        "system_id": system_id,
        "services": services
    }

@router.post("/network_interfaces_inventory")
async def put_network_interface_inventory(data: dict, db: Session = Depends(get_db)):
    try:
        system_id = data["system_id"]
        interfaces = data["network_interfaces"]

        store_network_interface_inventory(
            db=db,
            system_id=system_id,
            interfaces=interfaces,
        )

        return {
            "status": "success",
            "message": "Network interfaces inventory updated",
            "system_id": system_id,
            "total_interfaces": len(interfaces),
        }

    except KeyError as error:
        raise HTTPException(
            status_code=422,
            detail=f"Missing required field: {error.args[0]}",
        )

    except ValueError as error:
        raise HTTPException(
            status_code=422,
            detail=str(error),
        )


@router.get("/network_interfaces_inventory/{system_id}")
async def get_network_interface_inventory_endpoint(system_id: int, db: Session = Depends(get_db)):
    interfaces = get_network_interface_inventory(
        db=db,
        system_id=system_id,
    )

    return {
        "system_id": system_id,
        "network_interfaces": interfaces,
    }