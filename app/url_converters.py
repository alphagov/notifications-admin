from flask import abort
from notifications_utils.base64_uuid import base64_to_uuid, uuid_to_base64
from werkzeug.routing import BaseConverter, ValidationError

from app.constants import PlatformAdminServicePermissions
from app.models.feedback import PROBLEM_TICKET_TYPE, QUESTION_TICKET_TYPE
from app.models.service import Service


class AgreementTypeConverter(BaseConverter):
    regex = "(?:crown|non-crown)"


class TemplateTypeConverter(BaseConverter):
    regex = f"(?:{'|'.join(Service.TEMPLATE_TYPES)})"


class BrandingTypeConverter(BaseConverter):
    regex = "(?:email|letter)"


class DailyLimitTypeConverter(BaseConverter):
    regex = f"(?:{'|'.join(Service.TEMPLATE_TYPES)}|international_sms)"


class TicketTypeConverter(BaseConverter):
    regex = f"(?:{PROBLEM_TICKET_TYPE}|{QUESTION_TICKET_TYPE})"


class LetterFileExtensionConverter(BaseConverter):
    regex = "(?:pdf|png)"


class SimpleDateTypeConverter(BaseConverter):
    regex = r"([12]\d{3}-(0[1-9]|1[0-2])-(0[1-9]|[12]\d|3[01]))"


class PlatformAdminServicePermissionConverter(BaseConverter):
    regex = f"(?:{'|'.join(PlatformAdminServicePermissions)})"


class TemplatesViewEndpointConverter(BaseConverter):
    regex = "(?:add_new_template|templates|view_template)"


class LiteralWelshConverter(BaseConverter):
    regex = "(?:welsh)"


class TokenConverter(BaseConverter):
    regex = r"([a-zA-Z0-9_.=-]+)"


class TemporaryLetterBrandingFilename(BaseConverter):
    # Equivalent to "temp-<uuid4>"
    regex = r"(temp-[0-9a-f]{8}\-[0-9a-f]{4}\-[0-9a-f]{4}\-[89ab][0-9a-f]{3}\-[0-9a-f]{12})"


class Base64UUIDConverter(BaseConverter):
    def to_python(self, value):
        try:
            return base64_to_uuid(value)
        except ValueError as e:
            raise ValidationError from e

    def to_url(self, value):
        try:
            return uuid_to_base64(value)
        except Exception as e:
            raise ValidationError from e


def base64_to_uuid_or_404(value):
    try:
        return base64_to_uuid(value or "")
    except ValueError:
        abort(404)
