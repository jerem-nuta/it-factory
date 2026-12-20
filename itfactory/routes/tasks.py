"""2.3: the Running tasks panel. Each person sees the jobs they started; admins see every job of the admin pages."""

from fastapi import Depends

from ..answer import APIRouter
from .. import tasks
from ..core import Ctx, Stop, signed_in
from ..tables import Task

router = APIRouter(prefix="/api")


def _may_see(c: Ctx, x: Task) -> bool:
    return x.by == c.me or (c.is_admin and x.see == "admin")


@router.get("/tasks")
def running(c: Ctx = Depends(signed_in)):
    """Running tasks: GET /api/tasks. What runs now (with its step, progress and time left) and what ended lately."""
    return tasks.visible(c.s, c.me, c.is_admin)


@router.get("/tasks/{task_id}")
def one(task_id: str, c: Ctx = Depends(signed_in)):
    """One task: GET /api/tasks/{task_id}. For a progress bar on its own page."""
    x = c.s.get(Task, task_id)
    if x is None or not _may_see(c, x):
        raise Stop(404, "There is no such task.")
    return tasks.view(x, tasks.durations(c.s, {x.kind}), tasks.now())


@router.post("/tasks/{task_id}/stop")
def stop(task_id: str, c: Ctx = Depends(signed_in)):
    """Stop after this step: POST /api/tasks/{task_id}/stop. Who started it, or an admin. The step under way ends first.

    Activity: "Task stop asked".
    """
    x = c.s.get(Task, task_id, with_for_update=True)
    if x is None or not _may_see(c, x):
        raise Stop(404, "There is no such task.")
    if x.state not in tasks.LIVE:
        raise Stop(409, "This task has ended.")
    if x.kind not in tasks.STOPPABLE:
        raise Stop(409, f"{tasks.WORDS.get(x.kind, x.kind)} cannot be stopped in the middle: wait for its end.")
    x.stop = True
    c.audit("Task stop asked", x.title, f"on {x.server}, at: {x.step_name or 'its start'}")
    c.s.commit()
    return tasks.view(x, {}, tasks.now())
