import pytest

from app.notify_client.inbound_number_client import inbound_number_client
from tests.utils import RedisClientMock, uuid_a_str, uuid_B_str, uuid_b_str


@pytest.mark.parametrize(
    "inbound_number_id, data",
    [
        (None, {}),
        (uuid_a_str, {"inbound_number_id": uuid_a_str}),
    ],
)
def test_add_inbound_number_to_service(mocker, notify_admin, inbound_number_id, data):
    mock_redis_delete = mocker.patch("app.extensions.RedisClient.delete", new_callable=RedisClientMock)
    mock_redis_delete_by_pattern = mocker.patch(
        "app.extensions.RedisClient.delete_by_pattern", new_callable=RedisClientMock
    )
    mock_post = mocker.patch("app.notify_client.inbound_number_client.InboundNumberClient.post")

    inbound_number_client.add_inbound_number_to_service(uuid_B_str, inbound_number_id=inbound_number_id)

    mock_post.assert_called_once_with(f"inbound-number/service/{uuid_b_str}", data=data)

    mock_redis_delete.assert_called_with_args(f"service-{uuid_b_str}")
    mock_redis_delete_by_pattern.assert_called_with_args(f"service-{uuid_b_str}-template-*")
