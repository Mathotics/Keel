from fastapi import APIRouter

from keel.api.v1 import (
    access,
    boards,
    comments,
    dependencies,
    find,
    issues,
    labels,
    login,
    notes,
    notifications,
    profile,
    projects,
    query,
    recovery,
    reminders,
    series,
    sprints,
    users,
    widgets,
)

router = APIRouter(prefix="/api/v1")
router.include_router(login.router)
router.include_router(recovery.router)
router.include_router(users.router)
router.include_router(access.router)
router.include_router(profile.router)
router.include_router(notifications.router)
router.include_router(reminders.router)
router.include_router(projects.router)
router.include_router(notes.router)
router.include_router(issues.router)
router.include_router(labels.router)
router.include_router(boards.router)
router.include_router(sprints.router)
router.include_router(series.router)
router.include_router(dependencies.router)
router.include_router(comments.router)
router.include_router(find.router)
router.include_router(query.router)
router.include_router(widgets.router)
