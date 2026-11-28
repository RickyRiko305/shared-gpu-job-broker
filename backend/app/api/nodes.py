
from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Node
from app.services.scheduler import get_free_gpus

router = APIRouter(prefix="/nodes", tags=["Nodes"])


@router.get("")
def list_nodes(
    db: Session = Depends(get_db)
):
    nodes = db.scalars(
        select(Node).order_by(Node.id)
    ).all()

    result = []

    for node in nodes:
        result.append({
            "id": node.id,
            "provider_node_id": node.provider_node_id,
            "node_type": node.node_type,
            "team": node.team,
            "status": node.status,
            "total_gpus": node.total_gpus,
            "allocated_gpus": (
                node.total_gpus - get_free_gpus(db, node)
            ),
            "free_gpus": get_free_gpus(db, node),
            "launched_at": node.launched_at,
            "ready_at": node.ready_at,
            "terminated_at": node.terminated_at,
            "last_idle_at": node.last_idle_at,
        })

    return result
