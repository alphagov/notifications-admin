from unittest.mock import ANY, call

import pytest

from app import organisations_client
from tests.utils import (
    RedisClientMock,
    uuid_a,
    uuid_A_str,
    uuid_a_str,
    uuid_b,
    uuid_B_str,
    uuid_b_str,
)


@pytest.mark.parametrize(
    (
        "_get_items,"
        "expected_cache_get_calls,"
        "cache_value,"
        "expected_api_calls,"
        "expected_cache_set_calls,"
        "expected_return_value,"
    ),
    [
        (
            "get_domains",
            [
                call(
                    "domains",
                    skippable=True,
                ),
            ],
            b"""
                [
                    {"name": "org 1", "domains": ["a", "b", "c"]},
                    {"name": "org 2", "domains": ["c", "d", "e"]}
                ]
            """,
            [],
            [],
            ["a", "b", "c", "d", "e"],
        ),
        (
            "get_domains",
            [
                call(
                    "domains",
                    skippable=True,
                ),
                call(
                    "organisations",
                    skippable=True,
                ),
            ],
            None,
            [call(url="/organisations")],
            [
                call(
                    "organisations",
                    '[{"domains": ["x", "y", "z"]}]',
                    ex=2_419_200,
                    skippable=True,
                ),
                call(
                    "domains",
                    '["x", "y", "z"]',
                    ex=2_419_200,
                    skippable=True,
                ),
            ],
            "from api",
        ),
        (
            "get_organisations",
            [
                call(
                    "organisations",
                    skippable=True,
                ),
            ],
            b"""
                [
                    {"name": "org 1", "domains": ["a", "b", "c"]},
                    {"name": "org 2", "domains": ["c", "d", "e"]}
                ]
            """,
            [],
            [],
            [{"name": "org 1", "domains": ["a", "b", "c"]}, {"name": "org 2", "domains": ["c", "d", "e"]}],
        ),
        (
            "get_organisations",
            [
                call(
                    "organisations",
                    skippable=True,
                ),
            ],
            None,
            [call(url="/organisations")],
            [
                call(
                    "organisations",
                    '[{"domains": ["x", "y", "z"]}]',
                    ex=2_419_200,
                    skippable=True,
                ),
            ],
            "from api",
        ),
    ],
)
def test_returns_value_from_cache(
    notify_admin,
    mocker,
    _get_items,
    expected_cache_get_calls,
    cache_value,
    expected_return_value,
    expected_api_calls,
    expected_cache_set_calls,
):
    mock_redis_get = mocker.patch(
        "app.extensions.RedisClient.get",
        return_value=cache_value,
    )
    mock_api_get = mocker.patch(
        "app.notify_client.NotifyAdminAPIClient.get",
        return_value=[{"domains": ["x", "y", "z"]}],
    )
    mock_redis_set = mocker.patch(
        "app.extensions.RedisClient.set",
    )

    getattr(organisations_client, _get_items)()

    assert mock_redis_get.call_args_list == expected_cache_get_calls
    assert mock_api_get.call_args_list == expected_api_calls
    assert mock_redis_set.call_args_list == expected_cache_set_calls


def test_deletes_domain_cache(
    notify_admin,
    mocker,
    fake_uuid,
):
    mocker.patch("app.notify_client.current_user", id="1")
    mock_redis_delete = mocker.patch("app.extensions.RedisClient.delete", new_callable=RedisClientMock)
    mock_request = mocker.patch("notifications_python_client.base.BaseAPIClient.request")

    organisations_client.update_organisation(fake_uuid, foo="bar")

    mock_redis_delete.assert_called_with_subset_of_args("domains")
    assert len(mock_request.call_args_list) == 1


def test_update_organisation(notify_admin, mocker, fake_uuid):
    mock_redis_delete = mocker.patch("app.extensions.RedisClient.delete", new_callable=RedisClientMock)
    mock_post = mocker.patch("app.notify_client.organisations_api_client.OrganisationsClient.post")

    organisations_client.update_organisation(fake_uuid, foo="bar")

    mock_post.assert_called_with(url=f"/organisations/{fake_uuid}", data={"foo": "bar"})
    mock_redis_delete.assert_called_with_args(
        "organisation-6ce466d0-fd6a-11e5-82f5-e0accb9d11a6-email-branding-pool",
        "organisation-6ce466d0-fd6a-11e5-82f5-e0accb9d11a6-letter-branding-pool",
        "organisation-6ce466d0-fd6a-11e5-82f5-e0accb9d11a6-name",
        "organisations",
        "domains",
    )


def test_update_organisation_when_org_has_services(notify_admin, mocker, fake_uuid):
    mock_redis_delete = mocker.patch("app.extensions.RedisClient.delete", new_callable=RedisClientMock)
    mock_post = mocker.patch("app.notify_client.organisations_api_client.OrganisationsClient.post")

    organisations_client.update_organisation(
        fake_uuid,
        cached_service_ids=["a", "b", "c"],
        organisation_type="central",
    )

    mock_post.assert_called_with(url=f"/organisations/{fake_uuid}", data={"organisation_type": "central"})
    mock_redis_delete.assert_called_with_args(
        "service-a",
        "service-b",
        "service-c",
        "organisation-6ce466d0-fd6a-11e5-82f5-e0accb9d11a6-email-branding-pool",
        "organisation-6ce466d0-fd6a-11e5-82f5-e0accb9d11a6-letter-branding-pool",
        "organisation-6ce466d0-fd6a-11e5-82f5-e0accb9d11a6-name",
        "organisations",
        "domains",
    )


def test_add_brandings_to_email_branding_pool(notify_admin, mocker, fake_uuid):
    mock_redis_delete = mocker.patch("app.extensions.RedisClient.delete", new_callable=RedisClientMock)
    mock_post = mocker.patch("app.notify_client.organisations_api_client.OrganisationsClient.post")

    organisations_client.add_brandings_to_email_branding_pool(
        fake_uuid,
        branding_ids=["abcd", "efgh"],
    )
    mock_post.assert_called_with(
        url=f"/organisations/{fake_uuid}/email-branding-pool", data={"branding_ids": ["abcd", "efgh"]}
    )
    mock_redis_delete.assert_called_with_args(f"organisation-{fake_uuid}-email-branding-pool")


def test_update_service_organisation_deletes_cache(notify_admin, mocker, fake_uuid):
    mock_redis_delete = mocker.patch("app.extensions.RedisClient.delete", new_callable=RedisClientMock)
    mock_post = mocker.patch("app.notify_client.organisations_api_client.OrganisationsClient.post")

    organisations_client.update_service_organisation(service_id=fake_uuid, org_id=fake_uuid)

    mock_redis_delete.assert_called_with_args(
        "live-service-and-organisation-counts",
        "organisations",
        f"service-{fake_uuid}",
    )
    mock_post.assert_called_with(url=f"/organisations/{fake_uuid}/service", data=ANY)


def test_remove_user_from_organisation_deletes_user_cache(notify_admin, mocker):
    mock_redis_delete = mocker.patch("app.extensions.RedisClient.delete", new_callable=RedisClientMock)
    mock_delete = mocker.patch("app.notify_client.organisations_api_client.OrganisationsClient.delete")

    organisations_client.remove_user_from_organisation(
        org_id=uuid_A_str,
        user_id=uuid_B_str,
    )

    mock_redis_delete.assert_called_with_args(f"user-{uuid_b_str}")
    mock_delete.assert_called_with(f"/organisations/{uuid_a_str}/users/{uuid_b_str}")


def test_archive_organisation(notify_admin, mocker):
    mock_redis_delete = mocker.patch("app.extensions.RedisClient.delete", new_callable=RedisClientMock)
    mock_post = mocker.patch("app.notify_client.organisations_api_client.OrganisationsClient.post")

    organisations_client.archive_organisation(org_id=uuid_A_str)

    mock_redis_delete.assert_called_with_args(
        f"organisation-{uuid_a_str}-name",
        "domains",
        "organisations",
    )
    mock_post.assert_called_with(url=f"/organisations/{uuid_a_str}/archive", data=None)


def test_remove_email_branding_from_organisation_pool(notify_admin, mocker):
    mock_redis_delete = mocker.patch("app.extensions.RedisClient.delete", new_callable=RedisClientMock)
    mock_delete = mocker.patch("app.notify_client.organisations_api_client.OrganisationsClient.delete")

    organisations_client.remove_email_branding_from_pool(
        org_id=uuid_a,
        branding_id=uuid_b,
    )
    mock_redis_delete.assert_called_with_args(f"organisation-{uuid_a_str}-email-branding-pool")
    mock_delete.assert_called_with(f"/organisations/{uuid_a_str}/email-branding-pool/{uuid_b_str}")


def test_get_letter_branding_pool(notify_admin, mocker):
    mock_redis_set = mocker.patch("app.extensions.RedisClient.set")
    mock_get = mocker.patch(
        "app.notify_client.organisations_api_client.OrganisationsClient.get",
        return_value={"data": {"filename": "gov.svg"}},
    )

    organisations_client.get_letter_branding_pool(uuid_A_str)

    mock_redis_set.assert_called_once_with(
        f"organisation-{uuid_a_str}-letter-branding-pool",
        '{"filename": "gov.svg"}',
        ex=2_419_200,
        skippable=True,
    )
    mock_get.assert_called_with(url=f"/organisations/{uuid_a_str}/letter-branding-pool")


def test_add_brandings_to_letter_branding_pool(notify_admin, mocker, fake_uuid):
    mock_redis_delete = mocker.patch("app.extensions.RedisClient.delete", new_callable=RedisClientMock)
    mock_post = mocker.patch("app.notify_client.organisations_api_client.OrganisationsClient.post")

    organisations_client.add_brandings_to_letter_branding_pool(
        fake_uuid,
        branding_ids=["abcd", "efgh"],
    )
    mock_post.assert_called_with(
        url=f"/organisations/{fake_uuid}/letter-branding-pool", data={"branding_ids": ["abcd", "efgh"]}
    )
    mock_redis_delete.assert_called_with_args(f"organisation-{fake_uuid}-letter-branding-pool")


def test_remove_letter_branding_from_organisation_pool(notify_admin, mocker):
    mock_redis_delete = mocker.patch("app.extensions.RedisClient.delete", new_callable=RedisClientMock)
    mock_delete = mocker.patch("app.notify_client.organisations_api_client.OrganisationsClient.delete")

    organisations_client.remove_letter_branding_from_pool(
        org_id=uuid_B_str,
        branding_id=uuid_A_str,
    )
    mock_redis_delete.assert_called_with_args(f"organisation-{uuid_b_str}-letter-branding-pool")
    mock_delete.assert_called_with(f"/organisations/{uuid_b_str}/letter-branding-pool/{uuid_a_str}")


def test_notify_users_of_request_to_go_live_for_service(notify_admin, mocker, fake_uuid):
    mock_post = mocker.patch("app.notify_client.organisations_api_client.OrganisationsClient.post")

    organisations_client.notify_users_of_request_to_go_live_for_service(fake_uuid)

    mock_post.assert_called_with(
        url=f"/organisations/notify-users-of-request-to-go-live/{fake_uuid}",
        data=None,
    )
