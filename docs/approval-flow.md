# Approval flow

1. A task or process requests approval (status WAITING_FOR_APPROVAL).
2. Boss reviews pending approvals.
3. Boss approves or rejects.
4. On approve: linked task moves to RUNNING.
5. On reject: linked task moves to FAILED with error_code APPROVAL_REJECTED.
6. All decisions are recorded in AuditLog and create notifications.
