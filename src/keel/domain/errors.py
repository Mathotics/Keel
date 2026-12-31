from typing import Any, ClassVar


class KeelError(Exception):
    """Base class for errors Keel raises deliberately."""


class NotFoundError(KeelError):
    """A resource was addressed that does not exist."""

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class DomainError(KeelError):
    """A refused operation, carrying a code clients can branch on."""

    code: ClassVar[str] = "domain.error"
    status_code: ClassVar[int] = 409

    def __init__(self, message: str, **context: Any) -> None:
        super().__init__(message)
        self.message = message
        self.context: dict[str, Any] = dict(context)

    def as_detail(self) -> dict[str, Any]:
        return {
            "code": self.code,
            "message": self.message,
            "context": self.context,
        }


class DuplicateUserNameError(DomainError):
    code = "user.duplicate_name"


class InvalidUserNameError(DomainError):
    code = "user.invalid_name"
    status_code = 422


class UserInUseError(DomainError):
    code = "user.in_use"


class CannotDeleteSelfError(DomainError):
    code = "user.self"


class DuplicateUsernameError(DomainError):
    code = "user.duplicate_username"


class InvalidUsernameError(DomainError):
    code = "user.invalid_username"
    status_code = 422


class InvalidEmailError(DomainError):
    code = "user.invalid_email"
    status_code = 422


class EmailInUseError(DomainError):
    code = "user.email_taken"
    status_code = 422


class InvalidProfileNameError(DomainError):
    code = "user.invalid_profile_name"
    status_code = 422


class InvalidDateOfBirthError(DomainError):
    code = "user.invalid_date_of_birth"
    status_code = 422


class InvalidPasswordError(DomainError):
    code = "user.invalid_password"
    status_code = 422


class PasswordMismatchError(DomainError):
    code = "user.password_mismatch"
    status_code = 422


class CurrentPasswordError(DomainError):
    code = "user.current_password"
    status_code = 422


class InvalidTokenLabelError(DomainError):
    code = "user.invalid_token_label"
    status_code = 422


class DuplicateProjectKeyError(DomainError):
    code = "project.duplicate_key"


class InvalidProjectKeyError(DomainError):
    code = "project.invalid_key"
    status_code = 422


class InvalidProjectNameError(DomainError):
    code = "project.invalid_name"
    status_code = 422


class InvalidNoteError(DomainError):
    code = "note.invalid"
    status_code = 422


class InvalidSprintCadenceError(DomainError):
    code = "project.invalid_cadence"
    status_code = 422


class InvalidCurrencyError(DomainError):
    code = "project.invalid_currency"
    status_code = 422


class InvalidIssueError(DomainError):
    code = "issue.invalid"
    status_code = 422


class DuplicateSubmitError(DomainError):
    """The create key already filed an issue for someone else."""

    code = "issue.duplicate_submit"


class InvalidDurationError(DomainError):
    code = "issue.invalid_duration"
    status_code = 422


class InvalidCostError(DomainError):
    code = "issue.invalid_cost"
    status_code = 422


class InvalidCommentError(DomainError):
    code = "comment.invalid"
    status_code = 422


class InvalidNotificationError(DomainError):
    code = "notification.invalid"
    status_code = 422


class InvalidNotificationPreferenceError(DomainError):
    code = "notification.invalid_preference"
    status_code = 422


class InvalidParentTypeError(DomainError):
    code = "issue.invalid_parent_type"


class InvalidParentError(DomainError):
    code = "issue.invalid_parent"


class ParentCycleError(DomainError):
    code = "issue.parent_cycle"


class IssueHasChildrenError(DomainError):
    code = "issue.has_children"


class InvalidSprintError(DomainError):
    code = "sprint.invalid"
    status_code = 422


class SprintAlreadyActiveError(DomainError):
    code = "sprint.already_active"


class SprintInvalidTransitionError(DomainError):
    code = "sprint.invalid_transition"


class SprintProjectMismatchError(DomainError):
    code = "sprint.project_mismatch"


class DependencyCycleError(DomainError):
    code = "dependency.cycle"


class DependencySelfLinkError(DomainError):
    code = "dependency.self_link"


class DependencyDuplicateError(DomainError):
    code = "dependency.duplicate"


class InvalidSeriesError(DomainError):
    code = "series.invalid"
    status_code = 422


class SeriesStoppedError(DomainError):
    code = "series.stopped"


class PermissionDeniedError(DomainError):
    code = "access.denied"
    status_code = 403


class QueryRefusedError(DomainError):
    """A query call refused before any rows are returned."""

    status_code = 409


class QueryNotReadOnlyError(QueryRefusedError):
    code = "query.not_read_only"


class QueryMultipleStatementsError(QueryRefusedError):
    code = "query.multiple_statements"


class QuerySecretColumnError(QueryRefusedError):
    code = "query.secret_column"


class QueryTimeoutError(QueryRefusedError):
    code = "query.timeout"


class QueryInvalidError(QueryRefusedError):
    code = "query.invalid"


class LastOwnerError(DomainError):
    code = "access.last_owner"


class LastProjectOwnerError(DomainError):
    code = "access.last_project_owner"


class OwnerChangeDeniedError(DomainError):
    code = "access.owner_change"
    status_code = 403


class GlobalGrantDeniedError(DomainError):
    code = "access.global_grant"
    status_code = 403


class InvalidWidgetError(DomainError):
    code = "widget.invalid"
    status_code = 422


class WidgetKeyError(DomainError):
    code = "widget.key"
    status_code = 409


class InvalidReminderError(DomainError):
    code = "reminder.invalid"
    status_code = 422


class ReminderConflictError(DomainError):
    code = "reminder.conflict"
