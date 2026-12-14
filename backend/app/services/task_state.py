VALID_TRANSITIONS = {
    "CREATED": {"QUEUED", "CANCELLED", "BLOCKED", "EXPIRED"},
    "QUEUED": {"RUNNING", "CANCELLED", "BLOCKED", "EXPIRED"},
    "RUNNING": {"WAITING_FOR_APPROVAL", "SUCCEEDED", "FAILED", "CANCELLED", "BLOCKED", "EXPIRED"},
    "WAITING_FOR_APPROVAL": {"RUNNING", "CANCELLED", "BLOCKED", "FAILED", "EXPIRED"},
    "RETRY_WAIT": {"QUEUED", "CANCELLED", "BLOCKED", "EXPIRED"},
    "SUCCEEDED": set(),
    "FAILED": {"QUEUED", "RETRY_WAIT", "CANCELLED"},
    "BLOCKED": {"QUEUED", "CANCELLED", "EXPIRED"},
    "CANCELLED": set(),
    "EXPIRED": set(),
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
