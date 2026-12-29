from contextvars import ContextVar

from flask import current_app
from notifications_utils.local_vars import LazyLocalGetter
from werkzeug.local import LocalProxy

from app import memo_resetters
from app.notify_client import NotifyAdminAPIClient, cache
from app.utils.types import UUID_


class TemplateEmailFileClient(NotifyAdminAPIClient):
    def create_file(
        self,
        *,
        file_id,
        service_id,
        template_id,
        filename,
        created_by_id,
        retention_period=26,
        validate_users_email=True,
        link_text: str = "",
    ):
        data = {
            "id": str(file_id),
            "filename": filename,
            "created_by_id": created_by_id,
            "retention_period": retention_period,
            "validate_users_email": bool(validate_users_email),
            "link_text": link_text,
        }
        return self.post(f"/service/{UUID_(service_id)}/templates/{UUID_(template_id)}/template_email_files", data=data)

    def get_file_by_id(self, file_id, service_id, template_id):
        return self.get(
            f"/service/{UUID_(service_id)}/templates/{UUID_(template_id)}/template_email_files/{UUID_(file_id)}"
        )

    @cache.delete_by_pattern("service-{service_id}-template-{template_id}*")
    def update_file(
        self, file_id, service_id, template_id, *, link_text, retention_period, validate_users_email, pending
    ):
        data = {
            "link_text": link_text,
            "retention_period": retention_period,
            "validate_users_email": validate_users_email,
            "pending": pending,
        }
        return self.post(
            f"/service/{UUID_(service_id)}/templates/{UUID_(template_id)}/template_email_files/{UUID_(file_id)}",
            data=data,
        )


_template_email_file_api_client_context_var: ContextVar[TemplateEmailFileClient | None] = ContextVar(
    "template_email_file_api_client_context_var"
)
get_template_email_file_client: LazyLocalGetter[TemplateEmailFileClient] = LazyLocalGetter(
    _template_email_file_api_client_context_var,
    lambda: TemplateEmailFileClient(current_app),
)
memo_resetters.append(lambda: get_template_email_file_client.clear())
template_email_file_client: TemplateEmailFileClient = LocalProxy(get_template_email_file_client)  # type: ignore[assignment]
