from datetime import UTC, datetime
from enum import StrEnum, auto

from flask import abort
from werkzeug.utils import cached_property

from app.models import JSONModel, ModelList, UUIDStr
from app.notify_client.api_key_api_client import api_key_api_client


class APIKey(JSONModel):
    class Type(StrEnum):
        # must match key types in notifications-api/app/models.py
        normal = auto()
        team = auto()
        test = auto()

    created_at: datetime
    created_by: UUIDStr
    expiry_date: datetime | None
    key_type: Type
    last_used: datetime | None
    name: str

    __sort_attribute__ = "name"

    @classmethod
    def create(cls, service_id, name, key_type):
        return api_key_api_client.create_api_key(service_id=service_id, key_name=name, key_type=key_type)

    def revoke(self, *, service_id):
        api_key_api_client.revoke_api_key(service_id=service_id, key_id=self.id)

    @property
    def revoked(self) -> bool:
        return self.expiry_date and self.expiry_date < datetime.now(UTC)

    @property
    def needs_rotating(self) -> bool:
        if self.revoked:
            return False
        return self.created_at < datetime.now(UTC).replace(year=datetime.now(UTC).year - 1)


class APIKeys(ModelList):
    model = APIKey

    @staticmethod
    def _get_items(*args, **kwargs):
        return api_key_api_client.get_api_keys(*args, **kwargs)["apiKeys"]

    def get(self, id):
        for api_key in self:
            if api_key.id == id:
                return api_key
        abort(404)

    @cached_property
    def number_needing_rotation(self) -> int:
        return len(tuple(api_key for api_key in self if api_key.needs_rotating))
