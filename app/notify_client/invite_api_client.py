from contextvars import ContextVar

from flask import current_app
from notifications_utils.local_vars import LazyLocalGetter
from notifications_utils.url_safe_token import disallowed_characters_re
from werkzeug.local import LocalProxy

from app import memo_resetters
from app.notify_client import NotifyAdminAPIClient, _attach_current_user, cache
from app.utils.types import UUID_
from app.utils.user_permissions import (
    all_ui_permissions,
    translate_permissions_from_ui_to_db,
)


class InviteApiClient(NotifyAdminAPIClient):
    def __init__(self, app):
        super().__init__(app)

        self.admin_url = app.config["ADMIN_BASE_URL"]

    def create_invite(self, invite_from_id, service_id, email_address, permissions, auth_type, folder_permissions):
        data = {
            "service": service_id,
            "email_address": email_address,
            "from_user": invite_from_id,
            "permissions": ",".join(sorted(translate_permissions_from_ui_to_db(permissions))),
            "auth_type": auth_type,
            "invite_link_host": self.admin_url,
            "folder_permissions": folder_permissions,
        }
        data = _attach_current_user(data)
        resp = self.post(url=f"/service/{UUID_(service_id)}/invite", data=data)
        return resp["data"]

    def update_invite(self, *, service_id, invite_id, auth_type):
        data = {
            "auth_type": auth_type,
        }
        resp = self.post(url=f"/service/{UUID_(service_id)}/invite/{UUID_(invite_id)}", data=data)
        return resp["data"]

    def get_invites_for_service(self, service_id):
        return self.get(f"/service/{UUID_(service_id)}/invite")["data"]

    def get_invited_user(self, invited_user_id):
        return self.get(f"/invite/service/{UUID_(invited_user_id)}")["data"]

    def get_invited_user_for_service(self, service_id, invited_user_id):
        return self.get(f"/service/{UUID_(service_id)}/invite/{UUID_(invited_user_id)}")["data"]

    def get_count_of_invites_with_permission(self, service_id, permission):
        if permission not in all_ui_permissions:
            raise TypeError(f"{permission} is not a valid permission")
        return len(
            [
                invited_user
                for invited_user in self.get_invites_for_service(service_id)
                if invited_user.has_permission_for_service(service_id, permission)
            ]
        )

    def check_token(self, token):
        if disallowed_characters_re.search(token):
            raise ValueError(f"Disallowed character found in token {token!r}")
        return self.get(url=f"/invite/service/check/{token}")["data"]

    def cancel_invited_user(self, service_id, invited_user_id):
        data = {"status": "cancelled"}
        data = _attach_current_user(data)
        self.post(url=f"/service/{UUID_(service_id)}/invite/{UUID_(invited_user_id)}", data=data)

    @cache.delete("service-{service_id}")
    @cache.delete("user-{invited_user_id}")
    def accept_invite(self, service_id, invited_user_id):
        data = {"status": "accepted"}
        self.post(url=f"/service/{UUID_(service_id)}/invite/{UUID_(invited_user_id)}", data=data)


_invite_api_client_context_var: ContextVar[InviteApiClient | None] = ContextVar("invite_api_client")
get_invite_api_client: LazyLocalGetter[InviteApiClient] = LazyLocalGetter(
    _invite_api_client_context_var,
    lambda: InviteApiClient(current_app),
)
memo_resetters.append(lambda: get_invite_api_client.clear())
invite_api_client: InviteApiClient = LocalProxy(get_invite_api_client)  # type: ignore[assignment]
