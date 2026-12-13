VALID_TRANSITIONS = {
    "CREATED": {"QUEUED", "CANCELLED", "BLOCKED"},
    "QUEUED": {"RUNNING", "CANCELLED", "BLOCKED"},
    "RUNNING": {"WAITING_FOR_APPROVAL", "SUCCEEDED", "FAILED", "CANCELLED", "BLOCKED"},
    "WAITING_FOR_APPROVAL": {"RUNNING", "CANCELLED", "BLOCKED", "FAILED"},
    "SUCCEEDED": set(),
    "FAILED": {"QUEUED"},  # retry re-queue
    "BLOCKED": {"QUEUED", "CANCELLED"},
    "CANCELLED": set(),
}


class InvalidTransition(Exception):
    pass


def can_transition(current: str, target: str) -> bool:
    return target in VALID_TRANSITIONS.get(current, set())


def transition(task, target: str):
    if not can_transition(task.status, target):
        raise InvalidTransition(f"Cannot transition from {task.status} to {target}")
    task.status = target
    return task
