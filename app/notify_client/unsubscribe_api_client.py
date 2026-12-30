from contextvars import ContextVar

from flask import current_app
from notifications_python_client.errors import HTTPError
from notifications_utils.local_vars import LazyLocalGetter
from notifications_utils.url_safe_token import disallowed_characters_re
from werkzeug.local import LocalProxy

from app import memo_resetters
from app.notify_client import NotifyAdminAPIClient
from app.utils.types import UUID_


class UnsubscribeApiClient(NotifyAdminAPIClient):
    def unsubscribe(self, notification_id, token):
        if disallowed_characters_re.search(token):
            raise ValueError(f"Disallowed character found in token {token!r}")
        try:
            self.post(f"/unsubscribe/{UUID_(notification_id)}/{token}", None)
        except HTTPError as e:
            if e.status_code == 404:
                return False
            raise e
        return True


_unsubscribe_api_client_context_var: ContextVar[UnsubscribeApiClient | None] = ContextVar("unsubscribe_api_client")
get_unsubscribe_api_client: LazyLocalGetter[UnsubscribeApiClient] = LazyLocalGetter(
    _unsubscribe_api_client_context_var,
    lambda: UnsubscribeApiClient(current_app),
)
memo_resetters.append(lambda: get_unsubscribe_api_client.clear())
unsubscribe_api_client: UnsubscribeApiClient = LocalProxy(get_unsubscribe_api_client)  # type: ignore[assignment]
