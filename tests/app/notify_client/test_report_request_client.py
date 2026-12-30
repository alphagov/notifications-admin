from app.notify_client.report_request_api_client import ReportRequestClient
from tests.utils import (
    uuid_A_str,
    uuid_a_str,
    uuid_B_str,
    uuid_b_str,
)


def test_client_gets_report_request_by_service_id_and_report_request_id(mocker):
    mock_get = mocker.patch("app.notify_client.report_request_api_client.ReportRequestClient.get")

    client = ReportRequestClient(mocker.MagicMock())
    client.get_report_request(uuid_A_str, uuid_B_str)

    mock_get.assert_called_once_with(url=f"/service/{uuid_a_str}/report-request/{uuid_b_str}")


def test_create_report_request(mocker):
    report_type = "notifications_report"
    test_data = {"key": "value"}
    mock_post = mocker.patch("app.notify_client.report_request_api_client.ReportRequestClient.post")

    client = ReportRequestClient(mocker.MagicMock())
    report_id = client.create_report_request(uuid_A_str, report_type, test_data)

    mock_post.assert_called_once_with(
        url=f"/service/{uuid_a_str}/report-request?report_type={report_type}", data=test_data
    )
    assert report_id


def test_create_report_request_bad_report_type(mocker):
    report_type = "foo&mischief=maximum"
    test_data = {"key": "value"}
    mock_post = mocker.patch("app.notify_client.report_request_api_client.ReportRequestClient.post")

    client = ReportRequestClient(mocker.MagicMock())
    report_id = client.create_report_request(uuid_A_str, report_type, test_data)

    mock_post.assert_called_once_with(
        url=f"/service/{uuid_a_str}/report-request?report_type=foo%26mischief%3Dmaximum", data=test_data
    )
    assert report_id
