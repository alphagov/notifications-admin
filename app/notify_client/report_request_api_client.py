from contextvars import ContextVar
from urllib.parse import quote_plus

from flask import current_app
from notifications_utils.local_vars import LazyLocalGetter
from werkzeug.local import LocalProxy

from app import memo_resetters
from app.notify_client import NotifyAdminAPIClient
from app.utils.types import UUID_


class ReportRequestClient(NotifyAdminAPIClient):
    def get_report_request(self, service_id, report_request_id):
        report_request = self.get(url=f"/service/{UUID_(service_id)}/report-request/{UUID_(report_request_id)}")

        return report_request

    def create_report_request(self, service_id, report_type, data):
        response = self.post(
            url=f"/service/{UUID_(service_id)}/report-request?report_type={quote_plus(report_type)}", data=data
        )

        return response["data"]["id"]


_report_request_api_client_context_var: ContextVar[ReportRequestClient | None] = ContextVar("report_request_api_client")
get_report_request_api_client: LazyLocalGetter[ReportRequestClient] = LazyLocalGetter(
    _report_request_api_client_context_var,
    lambda: ReportRequestClient(current_app),
)
memo_resetters.append(lambda: get_report_request_api_client.clear())
report_request_api_client: ReportRequestClient = LocalProxy(get_report_request_api_client)  # type: ignore[assignment]
