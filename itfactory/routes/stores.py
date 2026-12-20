"""2.3c: the Storage page and the Backup and replication page, for everyone, cut for each person (itfactory/stores.py)."""

from fastapi import Depends

from ..answer import APIRouter
from .. import stores, volumes
from ..core import Ctx, signed_in

router = APIRouter(prefix="/api")


@router.get("/storage")
def storage(c: Ctx = Depends(signed_in)):
    """Containers, volume groups and storage components: GET /api/storage."""
    return stores.storage(c)


@router.get("/storage/vms")
def storage_vms(cl: str = "", name: str = "", c: Ctx = Depends(signed_in)):
    """2.5d, the VMs with a disk in a container or a datastore: GET /api/storage/vms?cl=<cluster>&name=<container>. Anyone, for their own VMs."""
    return stores.stored(c, cl, name)


@router.get("/clusters/{cluster_id}/vgs")
def cluster_vgs(cluster_id: str, c: Ctx = Depends(signed_in)):
    """2.5d, the volume groups of a cluster and who uses each one: GET /api/clusters/{cluster_id}/vgs. Anyone, for those of their own VMs."""
    return volumes.table(c, cluster_id)


@router.get("/backups")
def backups(c: Ctx = Depends(signed_in)):
    """Protection policies and domains, copies and recovery points: GET /api/backups."""
    return stores.backups(c)
