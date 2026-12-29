from contextvars import ContextVar

from flask import current_app
from notifications_utils.local_vars import LazyLocalGetter
from werkzeug.local import LocalProxy

from app import memo_resetters
from app.notify_client import NotifyAdminAPIClient, _attach_current_user
from app.utils.types import UUID_


class ContactListApiClient(NotifyAdminAPIClient):
    def create_contact_list(
        self,
        *,
        service_id,
        upload_id,
        original_file_name,
        row_count,
        template_type,
    ):
        data = {
            "id": upload_id,
            "original_file_name": original_file_name,
            "row_count": row_count,
            "template_type": template_type,
        }

        data = _attach_current_user(data)
        job = self.post(url=f"/service/{UUID_(service_id)}/contact-list", data=data)

        return job

    def get_contact_lists(self, service_id):
        return self.get(f"/service/{UUID_(service_id)}/contact-list")

    def get_contact_list(self, *, service_id, contact_list_id):
        return self.get(f"/service/{UUID_(service_id)}/contact-list/{UUID_(contact_list_id)}")

    def delete_contact_list(self, *, service_id, contact_list_id):
        return self.delete(f"/service/{UUID_(service_id)}/contact-list/{UUID_(contact_list_id)}")


_contact_list_api_client_context_var: ContextVar[ContactListApiClient | None] = ContextVar("contact_list_api_client")
get_contact_list_api_client: LazyLocalGetter[ContactListApiClient] = LazyLocalGetter(
    _contact_list_api_client_context_var,
    lambda: ContactListApiClient(current_app),
)
memo_resetters.append(lambda: get_contact_list_api_client.clear())
contact_list_api_client: ContactListApiClient = LocalProxy(get_contact_list_api_client)  # type: ignore[assignment]
