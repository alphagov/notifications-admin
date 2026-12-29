from unittest.mock import Mock

from app.s3_client.s3_csv_client import set_metadata_on_csv_upload
from tests.utils import uuid_A_str, uuid_a_str, uuid_B_str, uuid_b_str


def test_sets_metadata(client_request, mocker):
    mocked_s3_object = Mock()
    mocked_get_s3_object = mocker.patch(
        "app.s3_client.s3_csv_client.get_csv_upload",
        return_value=mocked_s3_object,
    )

    set_metadata_on_csv_upload(uuid_A_str, uuid_B_str, foo="bar", baz=True)

    mocked_get_s3_object.assert_called_once_with(uuid_A_str, uuid_B_str, bucket=None)
    mocked_s3_object.copy_from.assert_called_once_with(
        CopySource=f"test-notifications-csv-upload/service-{uuid_a_str}-notify/{uuid_b_str}.csv",
        Metadata={"baz": "True", "foo": "bar"},
        MetadataDirective="REPLACE",
        ServerSideEncryption="AES256",
    )
