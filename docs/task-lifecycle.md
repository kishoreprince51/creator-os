# Task lifecycle

States: CREATED, QUEUED, RUNNING, WAITING_FOR_APPROVAL, SUCCEEDED, FAILED, BLOCKED, CANCELLED.

Valid transitions:
- CREATED -> QUEUED, CANCELLED, BLOCKED
- QUEUED -> RUNNING, CANCELLED, BLOCKED
- RUNNING -> WAITING_FOR_APPROVAL, SUCCEEDED, FAILED, CANCELLED, BLOCKED
- WAITING_FOR_APPROVAL -> RUNNING, CANCELLED, BLOCKED, FAILED
- FAILED -> QUEUED (retry)
- BLOCKED -> QUEUED, CANCELLED

Manager planning creates a parent task and child subtasks. Child tasks for unimplemented agents are BLOCKED with NOT_IMPLEMENTED. Retry is not allowed for NOT_IMPLEMENTED unless Boss overrides (retry policy marks permanent).
Idempotency keys prevent duplicate task creation.
