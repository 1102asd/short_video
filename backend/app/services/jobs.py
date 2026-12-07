from __future__ import annotations

import json
import threading
from collections.abc import Callable

from sqlalchemy import update
from sqlalchemy.orm import Session

from app.models import Job, Project, Scene, utcnow

JobRunner = Callable[[Session, Project, Job], None]
PROJECT_LOCKS: dict[str, threading.Lock] = {}
LOCKS_GUARD = threading.Lock()


class StaleJobError(RuntimeError):
    pass


def _project_lock(project_id: str) -> threading.Lock:
    with LOCKS_GUARD:
        return PROJECT_LOCKS.setdefault(project_id, threading.Lock())


def ensure_current_revision(session: Session, project: Project, job: Job) -> None:
    session.refresh(project)
    if project.revision != job.revision:
        raise StaleJobError("项目已修改，本次结果未发布")


def recover_interrupted_jobs(session_factory) -> None:
    with session_factory() as session:
        session.execute(
            update(Job)
            .where(Job.status.in_(("queued", "running")))
            .values(
                status="failed",
                progress=0,
                message="服务重启，请重试",
                error_message="任务被中断",
                updated_at=utcnow(),
            )
        )
        session.execute(
            update(Scene)
            .where(Scene.status == "generating")
            .values(status="failed", error_message="任务被中断，请重试")
        )
        session.commit()


def enqueue_job(
    app,
    project_id: str,
    kind: str,
    runner: JobRunner,
    payload: dict | None = None,
) -> Job:
    session_factory = app.state.session_factory
    with session_factory() as session:
        project = session.get(Project, project_id)
        if project is None:
            raise ValueError("项目不存在")
        job = Job(
            project_id=project_id,
            kind=kind,
            revision=project.revision,
            message="已进入生成队列",
            payload_json=json.dumps(payload or {}, ensure_ascii=False),
        )
        session.add(job)
        session.commit()
        session.refresh(job)
        job_id = job.id

    thread = threading.Thread(
        target=_execute_job,
        args=(session_factory, job_id, runner),
        daemon=True,
        name=f"mujian-job-{kind}",
    )
    thread.start()
    return job


def _execute_job(session_factory, job_id: str, runner: JobRunner) -> None:
    with session_factory() as session:
        initial = session.get(Job, job_id)
        if initial is None:
            return
        project_id = initial.project_id
    with _project_lock(project_id):
        with session_factory() as session:
            job = session.get(Job, job_id)
            if job is None:
                return
            project = session.get(Project, project_id)
            if project is None:
                job.status = "failed"
                job.message = "项目不存在"
                job.error_message = "项目不存在"
                session.commit()
                return
            job.status = "running"
            job.progress = 5
            job.message = "正在处理"
            job.updated_at = utcnow()
            session.commit()
            try:
                runner(session, project, job)
                if job.status == "running":
                    job.status = "succeeded"
                    job.progress = 100
                    if job.message == "正在处理":
                        job.message = "生成完成"
                job.updated_at = utcnow()
                session.commit()
            except StaleJobError as exc:
                session.rollback()
                job = session.get(Job, job_id)
                if job is not None:
                    job.status = "cancelled"
                    job.progress = 100
                    job.message = str(exc)
                    job.error_message = None
                    job.updated_at = utcnow()
                    session.commit()
            except Exception as exc:
                session.rollback()
                job = session.get(Job, job_id)
                if job is not None:
                    job.status = "failed"
                    job.progress = 0
                    job.message = (
                        "检索失败" if job.kind == "research" else "生成失败"
                    )
                    job.error_message = str(exc)
                    job.updated_at = utcnow()
                    session.commit()
