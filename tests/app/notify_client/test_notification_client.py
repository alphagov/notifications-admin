import uuid
from collections import namedtuple

import pytest

from app.models.notification import APINotifications
from app.notify_client.notification_api_client import NotificationApiClient
from tests import notification_json, single_notification_json
from tests.utils import uuid_A_str, uuid_a_str, uuid_B_str, uuid_b_str


@pytest.mark.parametrize(
    "arguments,expected_call",
    [
        ({}, {"url": f"/service/{uuid_a_str}/notifications", "params": {}}),
        ({"page": 99}, {"url": f"/service/{uuid_a_str}/notifications", "params": {"page": 99}}),
        (
            {"include_jobs": False},
            {"url": f"/service/{uuid_a_str}/notifications", "params": {"include_jobs": False}},
        ),
        (
            {"include_from_test_key": True},
            {
                "url": f"/service/{uuid_a_str}/notifications",
                "params": {"include_from_test_key": True},
            },
        ),
        (
            {"page": 48, "limit_days": 3},
            {
                "url": f"/service/{uuid_a_str}/notifications",
                "params": {"page": 48, "limit_days": 3},
            },
        ),
        (
            {"job_id": uuid_B_str},
            {
                "url": f"/service/{uuid_a_str}/job/{uuid_b_str}/notifications",
                "params": {},
            },
        ),
        (
            {"job_id": uuid_B_str, "page": 48},
            {
                "url": f"/service/{uuid_a_str}/job/{uuid_b_str}/notifications",
                "params": {"page": 48},
            },
        ),
        (
            {"job_id": uuid_B_str, "page": 48, "limit_days": 3},
            {
                "url": f"/service/{uuid_a_str}/job/{uuid_b_str}/notifications",
                "params": {"page": 48},
            },
        ),
    ],
)
def test_client_gets_notifications_for_service_and_job_by_page(mocker, arguments, expected_call):
    mock_get = mocker.patch("app.notify_client.notification_api_client.NotificationApiClient.get")
    NotificationApiClient(mocker.MagicMock()).get_notifications_for_service(uuid_A_str, **arguments)
    assert mock_get.mock_calls == [mocker.call(**expected_call)]


@pytest.mark.parametrize(
    "arguments,expected_call",
    [
        (
            {"to": "0793433"},
            {"url": f"/service/{uuid_a_str}/notifications", "data": {"to": "0793433"}},
        ),
        (
            {"to": "0793433", "job_id": uuid_B_str},
            {
                "url": f"/service/{uuid_a_str}/job/{uuid_b_str}/notifications",
                "data": {"to": "0793433"},
            },
        ),
        (
            {"to": "0793433", "page": 99},
            {
                "url": f"/service/{uuid_a_str}/notifications",
                "data": {"to": "0793433", "page": 99},
            },
        ),
        (
            {"to": "0793433", "limit_days": 3},
            {
                "url": f"/service/{uuid_a_str}/notifications",
                "data": {"to": "0793433", "limit_days": 3},
            },
        ),
        (
            {"to": "0793433", "job_id": uuid_B_str, "limit_days": 3},
            {
                "url": f"/service/{uuid_a_str}/job/{uuid_b_str}/notifications",
                "data": {"to": "0793433"},
            },
        ),
    ],
)
def test_client_gets_notifications_for_service_and_job_by_page_posts_for_to(mocker, arguments, expected_call):
    mock_post = mocker.patch("app.notify_client.notification_api_client.NotificationApiClient.post")
    NotificationApiClient(mocker.MagicMock()).get_notifications_for_service(uuid_A_str, **arguments)
    assert mock_post.mock_calls == [mocker.call(**expected_call)]


@pytest.mark.parametrize(
    "arguments,expected_call",
    [
        ({}, {"url": f"/service/{uuid_a_str}/notifications/csv", "params": {}}),
        (
            {"page": 99},
            {"url": f"/service/{uuid_a_str}/notifications/csv", "params": {"page": 99}},
        ),
        (
            {"job_id": uuid_B_str},
            {
                "url": f"/service/{uuid_a_str}/job/{uuid_b_str}/notifications",
                "params": {"format_for_csv": True},
            },
        ),
        (
            {"job_id": uuid_B_str, "page_size": 10},
            {
                "url": f"/service/{uuid_a_str}/job/{uuid_b_str}/notifications",
                "params": {"page_size": 10, "format_for_csv": True},
            },
        ),
        (
            {
                "page": 48,
                "limit_days": 3,
                "older_than": "5678",
                "page_size": 10,
                "template_type": "sms",
                "status": "delivered",
            },
            {
                "url": f"/service/{uuid_a_str}/notifications/csv",
                "params": {
                    "page": 48,
                    "limit_days": 3,
                    "older_than": "5678",
                    "page_size": 10,
                    "template_type": "sms",
                    "status": "delivered",
                },
            },
        ),
    ],
)
def test_client_gets_notifications_for_service_for_csv(mocker, arguments, expected_call):
    mock_get = mocker.patch("app.notify_client.notification_api_client.NotificationApiClient.get")
    NotificationApiClient(mocker.MagicMock()).get_notifications_for_service_for_csv(uuid_A_str, **arguments)
    assert mock_get.mock_calls == [mocker.call(**expected_call)]


def test_send_notification(
    notify_admin,
    client_request,
    active_user_with_permissions,
    mocker,
):
    mock_post = mocker.patch("app.notify_client.notification_api_client.NotificationApiClient.post")
    NotificationApiClient(notify_admin).send_notification(
        uuid_B_str,
        template_id="bar",
        recipient="07700900001",
        personalisation=None,
        sender_id=None,
    )
    mock_post.assert_called_once_with(
        url=f"/service/{uuid_b_str}/send-notification",
        data={
            "template_id": "bar",
            "to": "07700900001",
            "personalisation": None,
            "created_by": active_user_with_permissions["id"],
        },
    )


def test_send_precompiled_letter(
    notify_admin,
    client_request,
    active_user_with_permissions,
    mocker,
):
    mock_post = mocker.patch("app.notify_client.notification_api_client.NotificationApiClient.post")
    NotificationApiClient(notify_admin).send_precompiled_letter(
        uuid_A_str,
        "my_file.pdf",
        "file-ID",
        "second",
        "Bugs Bunny, 12 Hole Avenue, Looney Town",
    )
    mock_post.assert_called_once_with(
        url=f"/service/{uuid_a_str}/send-pdf-letter",
        data={
            "filename": "my_file.pdf",
            "file_id": "file-ID",
            "created_by": active_user_with_permissions["id"],
            "postage": "second",
            "recipient_address": "Bugs Bunny, 12 Hole Avenue, Looney Town",
        },
    )


def test_get_notification(mocker):
    mock_get = mocker.patch("app.notify_client.notification_api_client.NotificationApiClient.get")
    NotificationApiClient(mocker.MagicMock()).get_notification(uuid_B_str, uuid_A_str)
    mock_get.assert_called_once_with(url=f"/service/{uuid_b_str}/notifications/{uuid_a_str}")


@pytest.mark.parametrize(
    "letter_status, expected_status",
    [
        ("created", "accepted"),
        ("sending", "accepted"),
        ("delivered", "received"),
        ("returned-letter", "received"),
        ("technical-failure", "technical-failure"),
    ],
)
def test_get_api_notifications_changes_letter_statuses(mocker, letter_status, expected_status):
    service_id = str(uuid.uuid4())
    sms_notification = single_notification_json(service_id, notification_type="sms", status="created")
    email_notification = single_notification_json(service_id, notification_type="email", status="created")
    letter_notification = single_notification_json(service_id, notification_type="letter", status=letter_status)
    notis = notification_json(service_id=service_id, rows=0)
    notis["notifications"] = [sms_notification, email_notification, letter_notification]

    mocker.patch("app.models.notification.Notifications._get_items", return_value=notis)

    ret = APINotifications(service_id)

    assert ret[0].notification_type == "sms"
    assert ret[1].notification_type == "email"
    assert ret[2].notification_type == "letter"
    assert ret[0].status == "created"
    assert ret[1].status == "created"
    assert ret[2].status == expected_status


def test_update_notification_to_cancelled(mocker):
    mock_post = mocker.patch("app.notify_client.notification_api_client.NotificationApiClient.post")
    NotificationApiClient(mocker.MagicMock()).update_notification_to_cancelled(uuid_B_str, uuid_A_str)
    mock_post.assert_called_once_with(
        url=f"/service/{uuid_b_str}/notifications/{uuid_a_str}/cancel",
        data={},
    )


def test_get_notification_count_for_job_id(mocker):
    mock_get = mocker.patch("app.notify_client.notification_api_client.NotificationApiClient.get")
    NotificationApiClient(mocker.MagicMock()).get_notification_count_for_job_id(
        service_id=uuid_B_str, job_id=uuid_A_str
    )
    mock_get.assert_called_once_with(
        url=f"/service/{uuid_b_str}/job/{uuid_a_str}/notification_count",
    )


NotificationCountTestCase = namedtuple("NotificationCountTestCase", ["template_type", "limit_days", "expected_count"])


@pytest.mark.parametrize(
    "test_case",
    [
        NotificationCountTestCase(template_type="sms", limit_days=7, expected_count=42),
        NotificationCountTestCase(template_type="email", limit_days=30, expected_count=15),
        NotificationCountTestCase(template_type="letter", limit_days=1, expected_count=0),
    ],
)
def test_get_notifications_count_for_service(mocker, test_case):
    mock_get = mocker.patch("app.notify_client.notification_api_client.NotificationApiClient.get")
    mock_get.return_value = {"notifications_sent_count": test_case.expected_count}

    result = NotificationApiClient(mocker.MagicMock()).get_notifications_count_for_service(
        service_id=uuid_A_str,
        template_type=test_case.template_type,
        limit_days=test_case.limit_days,
    )

    mock_get.assert_called_once_with(
        url=f"/service/{uuid_a_str}/notifications/count",
        params={"template_type": test_case.template_type, "limit_days": test_case.limit_days},
    )
    assert result == test_case.expected_count
