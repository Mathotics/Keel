from keel.db.models.access import (
    PermissionDependency,
    PermissionRow,
    ProjectEveryonePermission,
    ProjectEveryoneRole,
    Role,
    RolePermission,
    UserPermission,
    UserRole,
)
from keel.db.models.api_token import ApiToken
from keel.db.models.auth_session import AuthSession
from keel.db.models.board import Board
from keel.db.models.comment import Comment
from keel.db.models.dependency import Dependency
from keel.db.models.issue import Issue
from keel.db.models.issue_history import IssueHistory
from keel.db.models.label import IssueLabel, Label, SeriesItemLabel, SeriesLabel
from keel.db.models.login_failure import LoginFailure
from keel.db.models.note import NoteComment, NotePage, NoteSection
from keel.db.models.notice import Notice, NotificationPreference
from keel.db.models.password_reset import PasswordResetToken
from keel.db.models.phone_device import PhoneDevice, PhoneTopic
from keel.db.models.project import Project
from keel.db.models.reminder import ReminderIssueState, ReminderRule
from keel.db.models.request_log import RequestLog
from keel.db.models.series import Series, SeriesItem, SeriesSkip
from keel.db.models.sprint import Sprint
from keel.db.models.user import User
from keel.db.models.widget import HomeWidgetSeed, UserWidget

__all__ = [
    "ApiToken",
    "PermissionDependency",
    "PermissionRow",
    "ProjectEveryonePermission",
    "ProjectEveryoneRole",
    "Role",
    "RolePermission",
    "UserPermission",
    "UserRole",
    "AuthSession",
    "Board",
    "Comment",
    "Dependency",
    "Issue",
    "IssueHistory",
    "IssueLabel",
    "Label",
    "LoginFailure",
    "NoteComment",
    "NotePage",
    "NoteSection",
    "Notice",
    "NotificationPreference",
    "PasswordResetToken",
    "PhoneDevice",
    "PhoneTopic",
    "Project",
    "ReminderIssueState",
    "ReminderRule",
    "RequestLog",
    "Series",
    "SeriesItem",
    "SeriesItemLabel",
    "SeriesLabel",
    "SeriesSkip",
    "Sprint",
    "User",
    "HomeWidgetSeed",
    "UserWidget",
]

from keel.db.search import register_search_indexes

register_search_indexes()
