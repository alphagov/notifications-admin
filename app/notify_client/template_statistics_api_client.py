from contextvars import ContextVar

from flask import current_app
from notifications_utils.local_vars import LazyLocalGetter
from werkzeug.local import LocalProxy

from app import memo_resetters
from app.notify_client import NotifyAdminAPIClient
from app.utils.types import UUID_


class TemplateStatisticsApiClient(NotifyAdminAPIClient):
    def get_template_statistics_for_service(self, service_id, limit_days=None):
        params = {}
        if limit_days is not None:
            params["limit_days"] = limit_days

        return self.get(url=f"/service/{UUID_(service_id)}/template-statistics", params=params)["data"]

    def get_template_statistics_for_service_live(self, service_id, limit_days=None):
        params = {}
        if limit_days is not None:
            params["limit_days"] = limit_days

        return self.get(url=f"/service/{UUID_(service_id)}/template-statistics/live", params=params)["data"]

    def get_monthly_template_usage_for_service(self, service_id, year):
        return self.get(url=f"/service/{UUID_(service_id)}/notifications/templates_usage/monthly?year={int(year)}")[
            "stats"
        ]

    def get_last_used_date_for_template(self, service_id, template_id):
        return self.get(url=f"/service/{UUID_(service_id)}/template-statistics/last-used/{UUID_(template_id)}")[
            "last_date_used"
        ]


_template_statistics_client_context_var: ContextVar[TemplateStatisticsApiClient | None] = ContextVar(
    "template_statistics_client"
)
get_template_statistics_client: LazyLocalGetter[TemplateStatisticsApiClient] = LazyLocalGetter(
    _template_statistics_client_context_var,
    lambda: TemplateStatisticsApiClient(current_app),
)
memo_resetters.append(lambda: get_template_statistics_client.clear())
template_statistics_client: TemplateStatisticsApiClient = LocalProxy(get_template_statistics_client)  # type: ignore[assignment]
