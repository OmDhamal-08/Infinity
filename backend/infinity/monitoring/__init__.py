"""Local-first Windows activity monitoring, classification, and browser bridge."""

from infinity.monitoring.activity_service import (
    ActivityService,
    DailyActivitySummary,
    ForegroundAppEvent,
    MonitoringStatus,
    SubjectDuration,
)
from infinity.monitoring.classifier import ActivityClassifier, normalize_domain
from infinity.monitoring.repository import (
    ActivityCategory,
    ActivityKind,
    ActivityRepository,
    ActivityRuleRecord,
    ActivitySessionRecord,
    RuleKind,
)

__all__ = [
    "ActivityCategory",
    "ActivityClassifier",
    "ActivityKind",
    "ActivityRepository",
    "ActivityRuleRecord",
    "ActivityService",
    "ActivitySessionRecord",
    "DailyActivitySummary",
    "ForegroundAppEvent",
    "MonitoringStatus",
    "RuleKind",
    "SubjectDuration",
    "normalize_domain",
]
