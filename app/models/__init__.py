# SPDX-License-Identifier: AGPL-3.0-or-later
"""The database models, one module per domain.

Every model, table, helper and constant is re-exported here, so
``from app.models import User, db`` keeps working. Importing every module
also registers every class, which relationships declared by class name
need."""

from ..websites import load_all
from .alerts import AlertGroup, alert_group_users
from .backups import (
    BACKUP_KINDS,
    BACKUP_STATUS,
    BackupRun,
    BackupTarget,
    FrontendSyncPeer,
)
from .base import (
    db,
)
from .forms import (
    ContactReply,
    ContactSubmission,
    CustomForm,
    FormSubmission,
)
from .intergroup import (
    Fellowship,
    IntergroupAccount,
    IntergroupOfficer,
    TrustedServantBlast,
    TrustedServantSubscriber,
)
from .libraries import (
    INTERGROUP_LIBRARY_NAMES,
    DeletedFile,
    Library,
    LibraryCategory,
    LibraryItem,
    MediaItem,
    reading_categories,
)
from .logs import (
    ActivityLog,
    NotFoundEvent,
    NotificationDismissal,
    VisitorDay,
    VisitorEvent,
)
from .meetings import (
    DAYS_OF_WEEK,
    FILE_CATEGORIES,
    Location,
    Meeting,
    MeetingFile,
    MeetingLibrary,
    MeetingSchedule,
    MeetingScheduleChange,
    meeting_reading_public,
    meeting_reading_selections,
)
from .pages import (
    CustomFont,
    CustomIcon,
    CustomLayout,
    EntitySlugHistory,
    FrontendHeroButton,
    FrontendNavColumn,
    FrontendNavItem,
    FrontendNavLink,
    Page,
    PageRevision,
    Popup,
    UrlRedirect,
)
from .posts import (
    BlogCategory,
    BlogPost,
    BlogTag,
    Post,
    Story,
    WpFieldMapping,
    blog_post_categories,
    blog_post_tags,
)
from .recovery_contacts import (
    RecoveryContact,
    RecoveryContactAbuse,
    RecoveryContactLog,
    log_recovery_contact,
    record_recovery_contact_abuse,
)
from .runbook import (
    RunbookAccount,
    RunbookFactor,
    RunbookPage,
    RunbookPasswordChange,
    RunbookPayment,
    RunbookPerson,
    RunbookService,
    RunbookVersion,
)
from .site_settings import (
    NavLink,
    SiteSetting,
)
from .users import (
    ROLES,
    AccessRequest,
    IPBlock,
    LoginFailure,
    LoginSession,
    McpToken,
    PasswordResetToken,
    User,
)
from .zoom import (
    ZoomAccount,
    ZoomOtpEmail,
)

__all__ = [
    "AccessRequest",
    "ActivityLog",
    "AlertGroup",
    "BACKUP_KINDS",
    "BACKUP_STATUS",
    "BackupRun",
    "BackupTarget",
    "BlogCategory",
    "BlogPost",
    "BlogTag",
    "ContactReply",
    "ContactSubmission",
    "CustomFont",
    "CustomForm",
    "CustomIcon",
    "CustomLayout",
    "DAYS_OF_WEEK",
    "DeletedFile",
    "EntitySlugHistory",
    "FILE_CATEGORIES",
    "Fellowship",
    "FormSubmission",
    "FrontendHeroButton",
    "FrontendNavColumn",
    "FrontendNavItem",
    "FrontendNavLink",
    "FrontendSyncPeer",
    "INTERGROUP_LIBRARY_NAMES",
    "IPBlock",
    "IntergroupAccount",
    "IntergroupOfficer",
    "Library",
    "LibraryCategory",
    "LibraryItem",
    "Location",
    "LoginFailure",
    "LoginSession",
    "McpToken",
    "MediaItem",
    "Meeting",
    "MeetingFile",
    "MeetingLibrary",
    "MeetingSchedule",
    "MeetingScheduleChange",
    "NavLink",
    "NotFoundEvent",
    "NotificationDismissal",
    "Page",
    "PageRevision",
    "PasswordResetToken",
    "Popup",
    "Post",
    "ROLES",
    "RecoveryContact",
    "RecoveryContactAbuse",
    "RecoveryContactLog",
    "RunbookAccount",
    "RunbookFactor",
    "RunbookPage",
    "RunbookPasswordChange",
    "RunbookPayment",
    "RunbookPerson",
    "RunbookService",
    "RunbookVersion",
    "SiteSetting",
    "Story",
    "TrustedServantBlast",
    "TrustedServantSubscriber",
    "UrlRedirect",
    "User",
    "VisitorDay",
    "VisitorEvent",
    "WpFieldMapping",
    "ZoomAccount",
    "ZoomOtpEmail",
    "alert_group_users",
    "blog_post_categories",
    "blog_post_tags",
    "db",
    "log_recovery_contact",
    "meeting_reading_public",
    "meeting_reading_selections",
    "reading_categories",
    "record_recovery_contact_abuse",
]

# The models of modules (app/websites/).
load_all(__name__, __path__)
