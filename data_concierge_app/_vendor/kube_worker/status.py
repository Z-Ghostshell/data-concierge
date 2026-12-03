from __future__ import annotations

from kubernetes import client


def job_is_complete(job: client.V1Job) -> bool:
    status = job.status
    return bool(status and status.succeeded)


def job_is_failed(job: client.V1Job) -> bool:
    status = job.status
    return bool(status and status.failed)


def job_is_active(job: client.V1Job) -> bool:
    status = job.status
    return bool(status and status.active)
