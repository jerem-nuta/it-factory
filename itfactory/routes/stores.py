"""2.3c: the Storage page and the Backup and replication page, for everyone, cut for each person (itfactory/stores.py)."""

from fastapi import APIRouter, Depends

from .. import stores
from ..core import Ctx, signed_in

router = APIRouter(prefix="/api")


@router.get("/storage")
def storage(c: Ctx = Depends(signed_in)):
    """Containers, volume groups and storage components: GET /api/storage."""
    return stores.storage(c)


@router.get("/backups")
def backups(c: Ctx = Depends(signed_in)):
    """Protection policies and domains, copies and recovery points: GET /api/backups."""
    return stores.backups(c)
