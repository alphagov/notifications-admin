from unittest.mock import ANY

from flask import current_app

from app import invite_api_client
from tests.utils import uuid_A_str, uuid_a_str, uuid_B_str, uuid_b_str


def test_client_creates_invite(
    notify_admin,
    mocker,
    fake_uuid,
):
    mocker.patch("app.notify_client.current_user")

    mock_post = mocker.patch(
        "app.invite_api_client.post",
        return_value={
            "data": dict.fromkeys(
                {
                    "id",
                    "service",
                    "from_user",
                    "email_address",
                    "permissions",
                    "status",
                    "created_at",
                    "auth_type",
                    "folder_permissions",
                }
            )
        },
    )

    invite_api_client.create_invite(
        uuid_A_str, uuid_B_str, "test@example.com", {"send_messages"}, "sms_auth", [fake_uuid]
    )

    assert mock_post.mock_calls == [
        mocker.call(
            url=f"/service/{uuid_b_str}/invite",
            data={
                "auth_type": "sms_auth",
                "email_address": "test@example.com",
                "from_user": uuid_A_str,
                "service": uuid_B_str,
                "created_by": ANY,
                "permissions": "send_emails,send_letters,send_texts",
                "invite_link_host": current_app.config["ADMIN_BASE_URL"],
                "folder_permissions": [fake_uuid],
            },
        )
    ]


def test_client_update_invite(
    notify_admin,
    mocker,
    sample_invite,
):
    mocker.patch("app.notify_client.current_user")

    mock_post = mocker.patch(
        "app.invite_api_client.post",
        return_value={"data": sample_invite},
    )

    invite_api_client.update_invite(service_id=uuid_A_str, invite_id=uuid_B_str, auth_type="email_auth")

    mock_post.assert_called_once_with(
        url=f"/service/{uuid_a_str}/invite/{uuid_b_str}",
        data={
            "auth_type": "email_auth",
        },
    )


def test_client_returns_invite(notify_admin, sample_invite, mocker):
    sample_invite["status"] = "pending"
    service_id = sample_invite["service"]

    expected_data = {"data": [sample_invite]}

    expected_url = f"/service/{service_id}/invite"

    mock_get = mocker.patch("app.notify_client.invite_api_client.InviteApiClient.get", return_value=expected_data)

    invites = invite_api_client.get_invites_for_service(service_id)

    mock_get.assert_called_once_with(expected_url)
    assert len(invites) == 1
    assert invites[0]["status"] == "pending"
