import re
from contextvars import ContextVar

from flask import current_app
from notifications_utils.local_vars import LazyLocalGetter
from werkzeug.local import LocalProxy

from app import memo_resetters
from app.notify_client import NotifyAdminAPIClient
from app.utils.types import UUID_


class UploadApiClient(NotifyAdminAPIClient):
    def get_letters_by_service_and_print_day(
        self,
        service_id,
        *,
        letter_print_day,
        page=1,
    ):
        if re.search(r"[^\d-]", letter_print_day, flags=re.ASCII):
            raise ValueError(f"Disallowed character found in letter_print_day {letter_print_day!r}")
        return self.get(url=f"/service/{UUID_(service_id)}/upload/uploaded-letters/{letter_print_day}?page={int(page)}")


_upload_api_client_context_var: ContextVar[UploadApiClient | None] = ContextVar("upload_api_client")
get_upload_api_client: LazyLocalGetter[UploadApiClient] = LazyLocalGetter(
    _upload_api_client_context_var,
    lambda: UploadApiClient(current_app),
)
memo_resetters.append(lambda: get_upload_api_client.clear())
upload_api_client: UploadApiClient = LocalProxy(get_upload_api_client)  # type: ignore[assignment]
