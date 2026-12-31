# Organisation user permission codes
import enum
from datetime import UTC, datetime

JSON_UPDATES_BLUEPRINT_NAME = "json_updates"
NO_COOKIE_BLUEPRINT_NAME = "no_cookie"

MAX_NOTIFICATION_FOR_DOWNLOAD = 250000

PERMISSION_CAN_MAKE_SERVICES_LIVE = "can_make_services_live"

# Sign in methods
SIGN_IN_METHOD_TEXT = "text"
SIGN_IN_METHOD_TEXT_OR_EMAIL = "text-or-email"

# Service Join Request statuses
SERVICE_JOIN_REQUEST_PENDING = "pending"
SERVICE_JOIN_REQUEST_APPROVED = "approved"
SERVICE_JOIN_REQUEST_REJECTED = "rejected"
SERVICE_JOIN_REQUEST_CANCELLED = "cancelled"

# Report request report statuses
REPORT_REQUEST_PENDING = "pending"
REPORT_REQUEST_IN_PROGRESS = "in progress"
REPORT_REQUEST_STORED = "stored"
REPORT_REQUEST_FAILED = "failed"
REPORT_REQUEST_DELETED = "deleted"

# Allow upto 800,000 notifications to be requested in a report for phase 1a
REPORT_REQUEST_MAX_NOTIFICATIONS = 800_000

# First recorded usage for later endpoints is on 15 October 2026, 11:00:00
# meaning the deploy happened somewhere between 11am and 12pm UTC.
# So setting this to 12pm UTC just to be sure.
API_KEY_USAGE_START_DATE = datetime(2026, 10, 15, 12, 0, 0, tzinfo=UTC)


class PlatformAdminServicePermissions(enum.StrEnum):
    inbound_sms = enum.auto()
    email_auth = enum.auto()
    sms_to_uk_landlines = enum.auto()
    block_ofcom_protected_block = enum.auto()


# Language options supported for bilingual letter templates
class LetterLanguageOptions(enum.StrEnum):
    english = "english"
    welsh_then_english = "welsh_then_english"


# Service callbacks
class ServiceCallbackTypes(enum.StrEnum):
    delivery_status = "delivery_status"
    complaint = "complaint"
    returned_letter = "returned_letter"
    inbound_sms = "inbound_sms"


# Zendesk form topic IDs
class ZendeskTopicId(enum.StrEnum):
    topic_1 = "14225082291228"
    accessing_notify_1 = "14225263121692"
    topic_2 = "15432323861788"
    accessing_notify_2 = "15432373090716"
