import io
import logging
import uuid
from functools import partial
from io import BytesIO
from unittest.mock import ANY, Mock, call

import pytest
from flask import url_for
from notifications_python_client.errors import HTTPError
from notifications_utils.testing.comparisons import AnyInstanceOf, AnyStringMatching
from werkzeug.datastructures import FileStorage

from app.notify_client.document_download_api_client import DocumentDownloadError
from tests import UUID4_REGEX_PATTERN
from tests.conftest import (
    SERVICE_ONE_ID,
    create_template,
    normalize_spaces,
    sample_uuid,
)


@pytest.mark.parametrize(
    "template_content, expected_filenames_on_page",
    [
        (
            # No template content
            "",
            ["test_file_1.csv", "test_file_2.png"],
        ),
        (
            # Content order matches database order
            "((test_file_1.csv)) ((test_file_2.png))",
            ["test_file_1.csv", "test_file_2.png"],
        ),
        (
            # Content order does not match database order
            "((test_file_2.png)) ((test_file_1.csv))",
            ["test_file_2.png", "test_file_1.csv"],
        ),
        (
            # Content order does not match database order (case differs)
            "((TEST FILE 2.PNG)) ((TEST FILE 1.CSV))",
            ["test_file_2.png", "test_file_1.csv"],
        ),
        (
            # Content order does not match database order (extra, non-file placeholders)
            "((test_file_2.png)) ((first name)) ((last name)) ((test_file_1.csv))",
            ["test_file_2.png", "test_file_1.csv"],
        ),
    ],
)
def test_template_email_files_manage_files_page_displays_the_right_files_in_the_right_order(
    client_request,
    service_one,
    fake_uuid,
    test_template_email_files_data,
    test_data_for_a_template_email_file,
    mocker,
    template_content,
    expected_filenames_on_page,
):
    service_one["contact_link"] = "https://example.gov.uk"
    mocker.patch(
        "app.service_api_client.get_service_template",
        return_value={
            "data": create_template(
                template_id=fake_uuid,
                template_type="email",
                email_files=test_template_email_files_data,
                content=template_content,
            )
        },
    )
    page = client_request.get(
        "main.template_email_files",
        service_id=SERVICE_ONE_ID,
        template_id=fake_uuid,
    )

    assert page.select_one("h1").string.strip() == "Manage files"
    assert [normalize_spaces(row.text) for row in page.select("dt")] == expected_filenames_on_page

    assert (
        normalize_spaces(page.select_one('a[role="button"][data-module="govuk-button"]').get_text())
        == "Attach another file"
    )


def test_template_email_files_manage_files_page_raises_an_error_for_invalid_template_ids(
    client_request,
    service_one,
    fake_uuid,
    mocker,
):
    mocker.patch(
        "app.service_api_client.get_service_template",
        side_effect=HTTPError(response=Mock(status_code=404)),
    )

    client_request.get(
        "main.template_email_files",
        service_id=SERVICE_ONE_ID,
        template_id=fake_uuid,
        _expected_status=404,
    )


def test_template_email_files_manage_files_page_if_service_has_no_contact_link(
    client_request,
    service_one,
    fake_uuid,
    mocker,
):
    mocker.patch(
        "app.service_api_client.get_service_template",
        return_value={
            "data": create_template(
                template_id=fake_uuid,
                template_type="email",
            )
        },
    )
    client_request.get(
        "main.template_email_files",
        service_id=SERVICE_ONE_ID,
        template_id=fake_uuid,
        _expected_redirect=url_for(
            "main.setup_template_email_files",
            service_id=SERVICE_ONE_ID,
            template_id=fake_uuid,
        ),
    )


def test_template_email_files_manage_files_page_when_there_are_no_files_to_display(
    client_request,
    service_one,
    fake_uuid,
    mocker,
):
    service_one["contact_link"] = "https://example.gov.uk"

    mocker.patch(
        "app.service_api_client.get_service_template",
        return_value={
            "data": create_template(
                template_id=fake_uuid,
                template_type="email",
            )
        },
    )
    client_request.get(
        "main.template_email_files",
        service_id=SERVICE_ONE_ID,
        template_id=fake_uuid,
        _expected_redirect=url_for(
            "main.upload_template_email_files",
            service_id=SERVICE_ONE_ID,
            template_id=fake_uuid,
        ),
    )


def test_manage_a_template_email_file(
    service_one,
    fake_uuid,
    client_request,
    test_template_email_files_data,
    test_data_for_a_template_email_file,
    mocker,
):
    mocker.patch(
        "app.service_api_client.get_service_template",
        return_value={
            "data": create_template(
                template_id=fake_uuid,
                template_type="email",
                email_files=test_template_email_files_data,
            )
        },
    )
    mocker.patch(
        "app.notify_client.template_email_file_client.TemplateEmailFileClient.get_file_by_id",
        return_value={"data": test_template_email_files_data[0]},
    )
    page = client_request.get(
        "main.manage_a_template_email_file",
        service_id=SERVICE_ONE_ID,
        template_id=fake_uuid,
        template_email_file_id=test_data_for_a_template_email_file["id"],
    )

    assert page.select_one(".govuk-back-link")["href"] == url_for(
        "main.template_email_files", service_id=SERVICE_ONE_ID, template_id=fake_uuid
    )

    assert page.select_one("h1").string.strip() == test_data_for_a_template_email_file["filename"]

    rows = page.select("dl .govuk-summary-list__row:not(.govuk-visually-hidden)")
    assert [normalize_spaces(row.get_text(separator=" ", strip=True)) for row in rows] == [
        "Link text Not set Change link text for the file",
        (
            "Available for 90 weeks after sending (about 1 year, 9 months) "
            "Change how long the file should be available once it's sent"
        ),
        "Ask recipient for email address No Change if recipient should be asked for email address",
    ]
    delete_link = page.select_one("a.govuk-link.govuk-link--destructive")
    assert normalize_spaces(delete_link) == "Remove this file"
    assert (
        delete_link["href"]
        == f"/services/{SERVICE_ONE_ID}/templates/{fake_uuid}/files/{test_data_for_a_template_email_file['id']}?delete=true"  # noqa: E501
    )
    assert not page.select_one("div.banner-dangerous")
    page = client_request.get(
        "main.manage_a_template_email_file",
        service_id=SERVICE_ONE_ID,
        template_id=fake_uuid,
        template_email_file_id=test_data_for_a_template_email_file["id"],
        delete=True,
    )
    banner = page.select_one("div.banner-dangerous")
    assert (normalize_spaces(banner)) == "Are you sure you want to remove this file? Yes, remove"
    assert (
        banner.select_one("form")["action"]
        == f"/services/{SERVICE_ONE_ID}/templates/{fake_uuid}/files/{test_data_for_a_template_email_file['id']}?delete=true"  # noqa: E501
    )
    assert banner.select_one("form")["method"] == "post"


def test_post_delete_to_manage_a_template_email_file_updates_and_redirects(
    service_one,
    fake_uuid,
    client_request,
    test_template_email_files_data,
    test_data_for_a_template_email_file,
    mocker,
):
    mocker.patch(
        "app.service_api_client.get_service_template",
        return_value={
            "data": create_template(
                template_id=fake_uuid,
                template_type="email",
                email_files=test_template_email_files_data,
                content="This template contains an email file ((test_file_1.csv))",
            )
        },
    )
    mocker.patch(
        "app.notify_client.template_email_file_client.TemplateEmailFileClient.get_file_by_id",
        return_value={"data": test_template_email_files_data[0]},
    )
    mock_update_service_template = mocker.patch(
        "app.notify_client.service_api_client.ServiceAPIClient.update_service_template"
    )
    page = client_request.post(
        "main.manage_a_template_email_file",
        service_id=service_one["id"],
        template_id=fake_uuid,
        template_email_file_id=test_data_for_a_template_email_file["id"],
        delete=True,
        _follow_redirects=True,
    )
    mock_update_service_template.assert_called_once_with(
        service_id=service_one["id"],
        template_id=fake_uuid,
        content="This template contains an email file",
        archive_email_file_ids=[test_data_for_a_template_email_file["id"]],
    )
    assert normalize_spaces(page.select_one("h1.folder-heading")) == "sample template"
    assert normalize_spaces(page.select_one(".banner-default-with-tick")) == "‘test_file_1.csv’ has been removed"


def test_manage_a_template_email_file_raises_404_for_invalid_template_email_file_id(
    service_one,
    fake_uuid,
    client_request,
    mocker,
):
    mocker.patch(
        "app.service_api_client.get_service_template",
        return_value={
            "data": create_template(
                template_id=fake_uuid,
                template_type="email",
                email_files=[],
            )
        },
    )
    mocker.patch(
        "app.notify_client.template_email_file_client.TemplateEmailFileClient.get_file_by_id",
        side_effect=HTTPError(response=Mock(status_code=404)),
    )

    client_request.get(
        "main.manage_a_template_email_file",
        service_id=SERVICE_ONE_ID,
        template_id=fake_uuid,
        template_email_file_id="e9ecb3f2-8674-4436-b233-d2c16ad135e7",
        _expected_status=404,
    )


@pytest.mark.parametrize(
    "endpoint, page_title, form_label, path_segment",
    [
        (
            "main.change_link_text",
            "Add link text",
            "Link text (optional)",
            "change-link-text",
        ),
        (
            "main.change_data_retention_period",
            "How long the file is available",
            "Number of weeks recipients can access the file",
            "change-data-retention",
        ),
    ],
)
def test_file_settings_pages_for_link_text_and_retention_period(
    client_request,
    service_one,
    fake_uuid,
    endpoint,
    page_title,
    form_label,
    test_template_email_files_data,
    path_segment,
    mocker,
):
    template_id = fake_uuid
    mocker.patch(
        "app.service_api_client.get_service_template",
        return_value={
            "data": create_template(
                template_id=template_id,
                template_type="email",
                email_files=test_template_email_files_data,
            )
        },
    )
    mocker.patch(
        "app.notify_client.template_email_file_client.TemplateEmailFileClient.get_file_by_id",
        return_value={"data": test_template_email_files_data[0]},
    )
    template_email_file_id = test_template_email_files_data[0]["id"]
    page = client_request.get(
        endpoint,
        service_id=SERVICE_ONE_ID,
        template_id=template_id,
        template_email_file_id=template_email_file_id,
    )
    assert page.select_one("h1").string.strip() == page_title
    assert page.select_one("label").string.strip() == form_label
    form = page.select_one("form[method='post']")
    button = form.select_one(".govuk-button")
    expected_url = f"/services/{SERVICE_ONE_ID}/templates/{fake_uuid}/files/{template_email_file_id}/{path_segment}"
    assert button.text.strip() == "Continue"
    assert form["action"] == expected_url


def test_file_settings_pages_for_email_validation(
    client_request,
    service_one,
    fake_uuid,
    test_template_email_files_data,
    mocker,
):
    template_id = fake_uuid
    mocker.patch(
        "app.service_api_client.get_service_template",
        return_value={
            "data": create_template(
                template_id=template_id,
                template_type="email",
                email_files=test_template_email_files_data,
            )
        },
    )
    mocker.patch(
        "app.notify_client.template_email_file_client.TemplateEmailFileClient.get_file_by_id",
        return_value={"data": test_template_email_files_data[0]},
    )
    template_email_file_id = test_template_email_files_data[0]["id"]
    page = client_request.get(
        "main.change_email_validation",
        service_id=SERVICE_ONE_ID,
        template_id=template_id,
        template_email_file_id=template_email_file_id,
    )
    assert normalize_spaces(page.select_one("h1").text) == "Ask recipient for their email address"
    assert normalize_spaces(page.select_one("h1 + p").text) == (
        "The recipient must enter their email address before they can download ‘test_file_1.csv’."
    )
    assert normalize_spaces(page.select_one("legend").text) == (
        "Do you want the recipient to confirm their email address?"
    )
    assert [normalize_spaces(label.text) for label in page.select(".govuk-radios__item label")] == [
        "Yes",
        "No",
    ]

    form = page.select_one("form[method='post']")
    button = form.select_one(".govuk-button")
    expected_url = (
        f"/services/{SERVICE_ONE_ID}/templates/{fake_uuid}/files/{template_email_file_id}/change-email-validation"
    )
    assert normalize_spaces(button.text) == "Continue"
    assert form["action"] == expected_url


@pytest.mark.parametrize(
    "endpoint, file_setting, updated_value",
    [
        ("main.change_link_text", "link_text", "link text"),
        ("main.change_data_retention_period", "retention_period", 1),
        ("main.change_data_retention_period", "retention_period", 78),
    ],
)
def test_file_settings_page_post_the_right_data_for_retention_period_and_link_text(
    client_request,
    service_one,
    fake_uuid,
    endpoint,
    file_setting,
    updated_value,
    test_template_email_files_data,
    test_data_for_a_template_email_file,
    mocker,
):
    mocker.patch(
        "app.service_api_client.get_service_template",
        return_value={
            "data": create_template(
                template_id=fake_uuid,
                template_type="email",
                email_files=test_template_email_files_data,
            )
        },
    )
    test_template_email_files_data[0]["template_id"] = fake_uuid
    mocker.patch(
        "app.notify_client.template_email_file_client.TemplateEmailFileClient.get_file_by_id",
        return_value={"data": test_template_email_files_data[0]},
    )
    mock_post = mocker.patch("app.template_email_file_client.post")
    update_data = test_data_for_a_template_email_file
    update_data[file_setting] = updated_value
    client_request.post(
        endpoint,
        service_id=SERVICE_ONE_ID,
        template_id=fake_uuid,
        template_email_file_id=test_data_for_a_template_email_file["id"],
        _data=update_data,
        _expected_status=302,
    )
    expected_url = f"/service/{SERVICE_ONE_ID}/templates/{fake_uuid}/template_email_files/{update_data['id']}"
    args, kwargs = mock_post.call_args

    assert args[0] == expected_url
    assert kwargs["data"][file_setting] == update_data[file_setting]


@pytest.mark.parametrize(
    "retention_period, expected_error_message",
    (
        ("", "Enter a number of weeks"),
        ("hello", "Enter the number of weeks in digits"),
        ("0", "Enter a number of weeks"),
        ("79", "The number of weeks must be between 1 and 78"),
    ),
)
def test_validate_retention_period(
    client_request,
    service_one,
    fake_uuid,
    test_template_email_files_data,
    retention_period,
    expected_error_message,
    mocker,
):
    mocker.patch(
        "app.service_api_client.get_service_template",
        return_value={
            "data": create_template(
                template_id=fake_uuid,
                template_type="email",
                email_files=test_template_email_files_data,
            )
        },
    )
    test_template_email_files_data[0]["template_id"] = fake_uuid
    mocker.patch(
        "app.notify_client.template_email_file_client.TemplateEmailFileClient.get_file_by_id",
        return_value={"data": test_template_email_files_data[0]},
    )
    page = client_request.post(
        "main.change_data_retention_period",
        service_id=SERVICE_ONE_ID,
        template_id=fake_uuid,
        template_email_file_id=test_template_email_files_data[0]["id"],
        _data={"retention_period": retention_period},
        _expected_status=200,
    )

    assert normalize_spaces(page.select_one(".govuk-error-summary").text) == (
        f"There is a problem {expected_error_message}"
    )
    assert normalize_spaces(page.select_one(".govuk-error-message").text) == f"Error: {expected_error_message}"


def test_file_settings_page_post_the_right_data_for_email_validation(
    client_request,
    service_one,
    fake_uuid,
    test_template_email_files_data,
    test_data_for_a_template_email_file,
    mocker,
):
    mocker.patch(
        "app.service_api_client.get_service_template",
        return_value={
            "data": create_template(
                template_id=fake_uuid,
                template_type="email",
                email_files=test_template_email_files_data,
            )
        },
    )
    test_template_email_files_data[0]["template_id"] = fake_uuid
    mocker.patch(
        "app.notify_client.template_email_file_client.TemplateEmailFileClient.get_file_by_id",
        return_value={"data": test_template_email_files_data[0]},
    )
    mock_post = mocker.patch("app.template_email_file_client.post")
    update_data = test_data_for_a_template_email_file
    update_data["validate_users_email"] = True
    # add "enabled" key to update_data in order for the test to work with the OnOffSettingForm
    update_data["enabled"] = True
    client_request.post(
        "main.change_email_validation",
        service_id=SERVICE_ONE_ID,
        template_id=fake_uuid,
        template_email_file_id=update_data["id"],
        _data=update_data,
        _expected_status=302,
    )
    del update_data["enabled"]
    expected_url = f"/service/{SERVICE_ONE_ID}/templates/{fake_uuid}/template_email_files/{update_data['id']}"
    args, kwargs = mock_post.call_args
    assert args[0] == expected_url
    assert kwargs["data"]["validate_users_email"] is True


def test_create_file_redirects_to_manage_files_page(
    client_request,
    service_one,
    fake_uuid,
    test_template_email_files_data,
    mocker,
    active_user_with_permissions,
    mock_update_service,
    mock_get_service_email_template,
):
    service_one["contact_link"] = "htttps://example.gov.uk"
    active_user_with_permissions["permissions"][SERVICE_ONE_ID] = ["view_activity", "manage_templates"]
    client_request.login(active_user_with_permissions)
    file_id = uuid.uuid4()
    mocker.patch("app.document_download_api_client.file_check_and_antivirus_scan")
    mock_create_file = mocker.patch("app.models.template_email_file.TemplateEmailFile.create", return_value=file_id)
    mocker.patch(
        "app.notify_client.template_email_file_client.TemplateEmailFileClient.get_file_by_id",
        return_value={
            "data": {
                "filename": "tests/test_pdf_files/one_page_pdf.pdf",
                "id": str(file_id),
                "link_text": None,
                "retention_period": 78,
                "validate_users_email": False,
                "pending": True,
            }
        },
    )

    with open("tests/test_pdf_files/one_page_pdf.pdf", "rb") as file:
        page = client_request.post(
            "main.upload_template_email_files",
            service_id=SERVICE_ONE_ID,
            template_id=fake_uuid,
            _data={"file": file},
            _follow_redirects=True,
        )
    assert mock_create_file.call_args_list == [
        call(
            filename="tests/test_pdf_files/one_page_pdf.pdf",
            file_contents=AnyInstanceOf(FileStorage),
            template_id=fake_uuid,
        ),
    ]
    assert normalize_spaces(page.select_one("form .govuk-button")) == "Attach to template"
    assert page.select_one("form").get("method") == "post"
    assert (
        page.select_one("form").get("action")
        == f"/services/{SERVICE_ONE_ID}/templates/{fake_uuid}/files/{file_id}/make-live"
    )


@pytest.mark.parametrize(
    "file_contents",
    (
        b"                            ",
        b"number,colour\none, blue\ntwo,red\nthree,turquoise\n",
    ),
)
def test_files_are_not_mutated_by_form(
    caplog,
    client_request,
    service_one,
    fake_uuid,
    test_template_email_files_data,
    mocker,
    active_user_with_permissions,
    mock_update_service,
    mock_get_service_email_template,
    file_contents,
):
    service_one["contact_link"] = "htttps://example.gov.uk"
    active_user_with_permissions["permissions"][SERVICE_ONE_ID] = ["view_activity", "manage_templates"]
    client_request.login(active_user_with_permissions)
    file_id = uuid.uuid4()
    mocker.patch("app.document_download_api_client.file_check_and_antivirus_scan")
    mocker.patch("app.notify_client.template_email_file_client.TemplateEmailFileClient.create_file")
    mock_s3 = mocker.patch("app.s3_client.s3_template_email_file_upload_client.utils_s3upload")
    filename = "some_spreadsheet.csv"
    mocker.patch(
        "app.notify_client.template_email_file_client.TemplateEmailFileClient.get_file_by_id",
        return_value={
            "data": {
                "filename": filename,
                "id": str(file_id),
                "link_text": None,
                "retention_period": 78,
                "validate_users_email": False,
                "pending": True,
            }
        },
    )
    file_stream = BytesIO(file_contents)
    mock_file = FileStorage(stream=file_stream, filename=filename, name="file", content_type="text/csv")
    client_request.post(
        "main.upload_template_email_files",
        service_id=SERVICE_ONE_ID,
        template_id=fake_uuid,
        _data={"file": mock_file},
        _expected_status=302,
    )
    assert mock_s3.call_args_list[0][1].get("filedata") == file_contents


@pytest.mark.parametrize(
    "filename",
    (
        "tests/spreadsheet_files/excessive/too_many_email_addresses.csv",
        "tests/spreadsheet_files/excessive/too many email addresses.xlsx",
    ),
)
@pytest.mark.parametrize(
    "user_id, expected_grey_buttons",
    (
        (str(uuid.UUID(version=4, int=1)), True),
        (str(uuid.UUID(version=4, int=2)), False),
    ),
)
def test_cannot_upload_file_with_lots_of_email_addresses(
    caplog,
    client_request,
    service_one,
    fake_uuid,
    test_template_email_files_data,
    mocker,
    active_user_with_permissions,
    mock_update_service,
    mock_get_service_email_template,
    filename,
    user_id,
    expected_grey_buttons,
):
    service_one["contact_link"] = "htttps://example.gov.uk"
    active_user_with_permissions["permissions"][SERVICE_ONE_ID] = ["view_activity", "manage_templates"]
    active_user_with_permissions["id"] = user_id
    client_request.login(active_user_with_permissions)
    file_id = uuid.uuid4()
    mocker.patch("app.document_download_api_client.file_check_and_antivirus_scan")
    mock_create_file = mocker.patch("app.models.template_email_file.TemplateEmailFile.create", return_value=file_id)
    mocker.patch(
        "app.notify_client.template_email_file_client.TemplateEmailFileClient.get_file_by_id",
        return_value={
            "data": {
                "filename": "tests/test_pdf_files/one_page_pdf.pdf",
                "id": str(file_id),
                "link_text": None,
                "retention_period": 78,
                "validate_users_email": False,
                "pending": True,
            }
        },
    )

    with open(filename, "rb") as file:
        with caplog.at_level(logging.WARNING):
            page = client_request.post(
                "main.upload_template_email_files",
                service_id=SERVICE_ONE_ID,
                template_id=fake_uuid,
                _data={"file": file},
                _expected_status=200,
            )
    assert mock_create_file.call_args_list == []
    assert normalize_spaces(page.select_one(".govuk-error-summary").text) == (
        "There is a problem "
        "Your file contains too many email addresses. If you are trying to upload a list of "
        "recipients go back to your template and choose ‘Get ready to send’"
    )
    assert normalize_spaces(page.select_one(".govuk-error-message").text) == (
        "Your file contains too many email addresses. If you are trying to upload a list of "
        "recipients go back to your template and choose ‘Get ready to send’"
    )

    assert (f"Too many email addresses in {filename} uploaded to template {fake_uuid}") in caplog.messages
    assert caplog.records[0].template_page_grey_buttons == expected_grey_buttons
    assert caplog.records[0].user_id == user_id


def test_make_live_is_post_only(client_request, service_one, fake_uuid):
    client_request.get(
        "main.make_file_live",
        service_id=SERVICE_ONE_ID,
        template_id=fake_uuid,
        template_email_file_id=fake_uuid,
        _expected_status=405,
        _test_page_title=False,
    )


@pytest.mark.parametrize(
    "template_content, expected_calls",
    (
        (
            "Template content",
            [
                call(
                    template_id=sample_uuid(),
                    service_id=SERVICE_ONE_ID,
                    content="Template content\n\n((test_file_1.csv))",
                )
            ],
        ),
        ("Already has placeholder ((test_file_1.csv))", []),
        ("Already has placeholder in different case/whitespace ((TEST FILE 1.csv))", []),
    ),
)
def test_make_live_endpoint_calls_update_with_correct_args(
    client_request,
    service_one,
    fake_uuid,
    test_template_email_files_data,
    mocker,
    active_user_with_permissions,
    mock_update_service,
    mock_get_service_email_template,
    template_content,
    expected_calls,
):
    mocker.patch(
        "app.service_api_client.get_service_template",
        return_value={
            "data": create_template(
                template_id=fake_uuid,
                template_type="email",
                content=template_content,
            )
        },
    )
    file_data = {
        "filename": "test_file_1.csv",
        "id": "e9ecb3f2-8674-4436-b233-d2c16ad135e7",
        "link_text": None,
        "retention_period": 90,
        "validate_users_email": False,
        "pending": True,
        "template_id": fake_uuid,
    }
    mocker.patch(
        "app.notify_client.template_email_file_client.TemplateEmailFileClient.get_file_by_id",
        return_value={"data": file_data},
    )
    mock_template_update = mocker.patch("app.service_api_client.update_service_template")
    mock_template_email_file_update = mocker.patch("app.models.template_email_file.TemplateEmailFile.update")
    page = client_request.post(
        "main.make_file_live",
        service_id=SERVICE_ONE_ID,
        template_id=fake_uuid,
        template_email_file_id=file_data["id"],
        _follow_redirects=True,
    )
    assert mock_template_update.call_args_list == expected_calls
    assert mock_template_email_file_update.call_args_list == [call(pending=False)]
    assert normalize_spaces(page.select_one("h1.folder-heading")) == "sample template"
    assert normalize_spaces(page.select_one(".banner-default-with-tick")) == "‘test_file_1.csv’ attached to template"


@pytest.mark.parametrize("pending", [True, False])
def test_change_retention_period_page(
    client_request,
    service_one,
    fake_uuid,
    test_template_email_files_data,
    mocker,
    pending,
):
    test_template_email_files_data[0]["pending"] = pending
    test_template_email_files_data[1]["pending"] = pending
    mocker.patch(
        "app.service_api_client.get_service_template",
        return_value={
            "data": create_template(
                template_id=fake_uuid,
                template_type="email",
                email_files=test_template_email_files_data,
            )
        },
    )
    test_template_email_files_data[0]["template_id"] = fake_uuid
    mocker.patch(
        "app.notify_client.template_email_file_client.TemplateEmailFileClient.get_file_by_id",
        return_value={"data": test_template_email_files_data[0]},
    )

    page = client_request.get(
        "main.change_data_retention_period",
        service_id=SERVICE_ONE_ID,
        template_id=fake_uuid,
        template_email_file_id=test_template_email_files_data[0]["id"],
    )
    assert page.select_one("h1").string.strip() == "How long the file is available"
    assert normalize_spaces(page.select_one("p")) == (
        "Choose the length of time recipients can access ‘test_file_1.csv’."
    )
    assert page.select_one("label").string.strip() == "Number of weeks recipients can access the file"
    assert page.select_one("button[type=submit]").string.strip() == "Continue"


def test_setup_template_email_files_page(
    client_request,
    service_one,
    fake_uuid,
    mock_get_service_email_template,
):
    page = client_request.get(
        "main.setup_template_email_files",
        service_id=SERVICE_ONE_ID,
        template_id=fake_uuid,
    )
    assert normalize_spaces(page.select_one("h1").text) == "Send files by email"
    # Note that the rest of the tests for the form are in test_service_settings.py
    assert page.select_one("main form")
    assert [normalize_spaces(p.text) for p in page.select("main p.govuk-body")] == [
        "Upload a file, then send your recipients an email with a link to download it.",
        (
            "Add contact details for your service so your recipients can get in touch if there’s a problem. "
            "For example, if the link to download the file you sent them has expired."
        ),
    ]


def test_setup_template_email_files_page_without_manage_service_permission(
    client_request,
    service_one,
    fake_uuid,
    mock_get_service_email_template,
    active_user_with_permissions,
    mock_update_service,
):
    active_user_with_permissions["permissions"][SERVICE_ONE_ID] = ["view_activity", "manage_templates"]
    client_request.login(active_user_with_permissions)
    page = client_request.get(
        "main.setup_template_email_files",
        service_id=SERVICE_ONE_ID,
        template_id=fake_uuid,
    )
    assert normalize_spaces(page.select_one("h1").text) == "Send files by email"
    assert not page.select_one("main form")
    assert [normalize_spaces(p.text) for p in page.select("main p.govuk-body")] == [
        "Upload a file, then send your recipients an email with a link to download it.",
        (
            "Add contact details for your service so your recipients can get in touch if there’s a problem. "
            "For example, if the link to download the file you sent them has expired."
        ),
        "Ask a team member with the ‘Manage settings, team and usage’ permission to set this up for you.",
    ]

    client_request.post(
        "main.setup_template_email_files",
        service_id=SERVICE_ONE_ID,
        template_id=fake_uuid,
        _data={
            "contact_details_type": "url",
            "url": "http://example.com",
        },
        _expected_status=200,
    )
    assert mock_update_service.call_args_list == []


@pytest.mark.parametrize(
    "existing_files, expected_back_link",
    (
        (
            [],
            partial(url_for, "main.view_template"),
        ),
        (
            [
                {
                    "filename": "test_file_1.csv",
                    "id": "e9ecb3f2-8674-4436-b233-d2c16ad135e7",
                    "link_text": None,
                    "retention_period": 90,
                    "validate_users_email": False,
                    "pending": False,
                },
            ],
            partial(url_for, "main.template_email_files"),
        ),
    ),
)
@pytest.mark.parametrize(
    "template_type, contact_link, expected_status",
    (
        # Missing contact link
        ("email", "", 403),
        # With different template types
        ("email", "http://example.com", 200),
        ("sms", "http://example.com", 404),
        ("letter", "http://example.com", 404),
    ),
)
def test_get_upload_file_page(
    client_request,
    service_one,
    fake_uuid,
    template_type,
    contact_link,
    expected_status,
    existing_files,
    expected_back_link,
    mocker,
):
    mocker.patch(
        "app.service_api_client.get_service_template",
        return_value={
            "data": create_template(
                template_id=fake_uuid,
                template_type=template_type,
                email_files=existing_files,
            )
        },
    )
    service_one["contact_link"] = contact_link
    page = client_request.get(
        "main.upload_template_email_files",
        service_id=SERVICE_ONE_ID,
        template_id=fake_uuid,
        _expected_status=expected_status,
    )

    if expected_status > 200:
        return

    assert normalize_spaces(page.select_one("h1").text) == "Attach a file"

    assert page.select_one(".govuk-back-link")["href"] == expected_back_link(
        service_id=SERVICE_ONE_ID,
        template_id=fake_uuid,
    )

    file_upload_field = page.select_one("form[data-notify-module=file-upload] input[type=file]")
    assert file_upload_field["accept"] == (".csv,.jpeg,.jpg,.png,.xlsx,.doc,.docx,.pdf,.json,.odt,.rtf,.txt")
    assert file_upload_field["data-button-text"] == "Choose file"

    assert [normalize_spaces(li.text) for li in page.select("main ul li")] == [
        "CSV (.csv)",
        "image (.jpeg, .jpg, .png)",
        "Microsoft Excel Spreadsheet (.xlsx)",
        "Microsoft Word Document (.doc, .docx)",
        "PDF (.pdf)",
        "text (.json, .odt, .rtf, .txt)",
    ]


def test_get_upload_file_page_404s_if_invalid_template_id(client_request, service_one, fake_uuid, mocker):
    mocker.patch(
        "app.notify_client.service_api_client.service_api_client.get_service_template",
        side_effect=HTTPError(response=Mock(status_code=404)),
    )
    client_request.get(
        "main.upload_template_email_files",
        service_id=SERVICE_ONE_ID,
        template_id=fake_uuid,
        _expected_status=404,
    )


def test_upload_file_page_requires_file(
    client_request,
    fake_uuid,
    service_one,
    mock_get_service_email_template,
):
    service_one["contact_link"] = "https://example.com"
    page = client_request.post(
        "main.upload_template_email_files",
        service_id=SERVICE_ONE_ID,
        template_id=fake_uuid,
        _expected_status=200,
    )

    assert normalize_spaces(page.select_one(".govuk-error-summary")) == (
        "There is a problem You need to upload a file to submit"
    )
    assert normalize_spaces(page.select_one("form label .govuk-error-message")) == "You need to upload a file to submit"


@pytest.mark.parametrize(
    "test_file, expected_error_message",
    (
        ("tests/test_pdf_files/one_page_pdf.pdf", None),
        ("tests/spreadsheet_files/equivalents/excel 2007.xlsx", None),
        (
            "tests/spreadsheet_files/equivalents/EXCEL_95.XLS",
            ".XLS is not an allowed file format",
        ),
        ("tests/test_img_files/small-but-perfectly-formed.png", None),
        ("tests/test_pdf_files/big.pdf", "The file must be smaller than 2MB"),
        ("tests/text_files/without brackets.txt", None),
        ("tests/text_files/with (brackets).txt", "File name cannot contain brackets"),
        ("tests/text_files/no extension", "Not an allowed file format"),
    ),
)
def test_upload_file_page_validates_extensions(
    client_request,
    fake_uuid,
    service_one,
    mock_get_service_email_template,
    test_file,
    expected_error_message,
    mocker,
):
    mocker.patch("app.document_download_api_client.file_check_and_antivirus_scan")
    mock_s3 = mocker.patch("app.s3_client.s3_template_email_file_upload_client.utils_s3upload")
    mock_post = mocker.patch("app.template_email_file_client.post")
    mock_template_update = mocker.patch("app.service_api_client.update_service_template")
    service_one["contact_link"] = "https://example.com"
    if not expected_error_message:
        with open(test_file, "rb") as file:
            page = client_request.post(
                "main.upload_template_email_files",
                service_id=SERVICE_ONE_ID,
                template_id=fake_uuid,
                _data={"file": file},
                _expected_status=302,  # if the form validates we should redirect
            )
        assert mock_s3.called is True
        assert mock_post.called is True
        assert mock_template_update.called is False  # upload page shouldnt mutate the template
    else:
        with open(test_file, "rb") as file:
            page = client_request.post(
                "main.upload_template_email_files",
                service_id=SERVICE_ONE_ID,
                template_id=fake_uuid,
                _data={"file": file},
                _expected_status=200,  # if the form fails to validate we should return upload view with msg
            )

    error_message = page.select_one("form label .govuk-error-message")

    if expected_error_message:
        assert normalize_spaces(error_message.text) == expected_error_message
    else:
        assert normalize_spaces(page.select_one("h1").text) == "Redirecting..."
        redirect_message = normalize_spaces(page.select_one("p").text)
        assert "You should be redirected automatically to the target URL" in redirect_message
        assert f"/services/{SERVICE_ONE_ID}/templates/{fake_uuid}" in redirect_message
        assert not error_message


@pytest.mark.parametrize(
    "template_content",
    (
        "This is a file with a file placeholder",
        "This is a file with a file placeholder ((tests/test_pdf_files/one_page_pdf.pdf))",
    ),
)
def test_upload_file_does_not_update_template_content(
    client_request,
    fake_uuid,
    service_one,
    mocker,
    template_content,
):
    service_one["contact_link"] = "https://example.com"
    mocker.patch(
        "app.service_api_client.get_service_template",
        return_value={
            "data": create_template(
                template_id=fake_uuid,
                template_type="email",
                content=template_content,
            )
        },
    )
    mock_file_check_and_antivirus_scan = mocker.patch("app.document_download_api_client.file_check_and_antivirus_scan")
    mock_s3 = mocker.patch("app.s3_client.s3_template_email_file_upload_client.utils_s3upload")
    mock_post = mocker.patch("app.template_email_file_client.post")
    mock_template_update = mocker.patch("app.service_api_client.update_service_template")
    with open("tests/test_pdf_files/one_page_pdf.pdf", "rb") as file:
        client_request.post(
            "main.upload_template_email_files",
            service_id=SERVICE_ONE_ID,
            template_id=fake_uuid,
            _data={"file": file},
            _expected_status=302,
        )

    assert mock_file_check_and_antivirus_scan.called is True
    assert mock_template_update.call_args_list == []
    assert mock_s3.call_args_list == [
        call(
            filedata=ANY,
            region="eu-west-1",
            bucket_name="test-template-email-files",
            file_location=AnyStringMatching(rf"{SERVICE_ONE_ID}/{UUID4_REGEX_PATTERN}"),
            metadata={},
        ),
    ]
    assert mock_post.call_args_list == [
        call(
            f"/service/{SERVICE_ONE_ID}/templates/{fake_uuid}/template_email_files",
            data={
                "id": AnyStringMatching(UUID4_REGEX_PATTERN),
                "filename": "tests/test_pdf_files/one_page_pdf.pdf",
                "created_by_id": AnyStringMatching(UUID4_REGEX_PATTERN),
                "retention_period": 26,
                "validate_users_email": True,
                "link_text": "one_page_pdf",
            },
        ),
    ]


@pytest.mark.parametrize(
    "filename, expected_length, expected_status, expected_file_created",
    (
        (
            ("a" * 96) + ".pdf",
            100,
            302,
            True,
        ),
        (
            ("a" * 97) + ".pdf",
            101,
            200,
            False,
        ),
    ),
)
def test_upload_file_returns_error_if_filename_is_too_long(
    client_request,
    fake_uuid,
    service_one,
    mocker,
    mock_get_service_email_template,
    filename,
    expected_status,
    expected_length,
    expected_file_created,
):
    assert len(filename) == expected_length
    service_one["contact_link"] = "https://example.com"
    mocker.patch("app.document_download_api_client.file_check_and_antivirus_scan")
    mock_s3 = mocker.patch("app.s3_client.s3_template_email_file_upload_client.utils_s3upload")
    mock_post = mocker.patch("app.template_email_file_client.post")

    page = client_request.post(
        "main.upload_template_email_files",
        service_id=SERVICE_ONE_ID,
        template_id=fake_uuid,
        _data={"file": (BytesIO(b"abcdef"), filename)},
        _expected_status=expected_status,
    )

    if expected_status < 300:
        assert normalize_spaces(page.select_one(".govuk-error-message").text) == (
            f"File name cannot be longer than 100 characters (‘{filename}’ is 101 characters)"
        )

    assert mock_s3.called is expected_file_created
    assert mock_post.called is expected_file_created


@pytest.mark.parametrize(
    "existing_filename",
    (
        ("tests/test_pdf_files/one_page_pdf.pdf"),
        ("tests/test_pdf_files/ONE-PAGE PDF.PDF"),
    ),
)
def test_upload_file_returns_error_if_file_with_same_name_exists(
    client_request,
    fake_uuid,
    service_one,
    mocker,
    existing_filename,
):
    service_one["contact_link"] = "https://example.com"
    mocker.patch(
        "app.service_api_client.get_service_template",
        return_value={
            "data": create_template(
                template_id=fake_uuid,
                template_type="email",
                email_files=[
                    {
                        "id": fake_uuid,
                        "filename": existing_filename,
                        "link_text": None,
                        "retention_period": 90,
                        "validate_users_email": False,
                    },
                ],
            )
        },
    )

    mock_file_check_and_antivirus_scan = mocker.patch("app.document_download_api_client.file_check_and_antivirus_scan")
    mock_s3 = mocker.patch("app.s3_client.s3_template_email_file_upload_client.utils_s3upload")
    mock_post = mocker.patch("app.template_email_file_client.post")
    mock_template_update = mocker.patch("app.service_api_client.update_service_template")
    with open("tests/test_pdf_files/one_page_pdf.pdf", "rb") as file:
        page = client_request.post(
            "main.upload_template_email_files",
            service_id=SERVICE_ONE_ID,
            template_id=fake_uuid,
            _data={"file": file},
            _expected_status=200,
        )
    assert normalize_spaces(page.select_one(".govuk-error-message").text) == (
        "Your template already has a file called ‘tests/test_pdf_files/one_page_pdf.pdf’"
    )
    assert mock_file_check_and_antivirus_scan.call_args_list == []
    assert mock_template_update.call_args_list == []
    assert mock_s3.call_args_list == []
    assert mock_post.call_args_list == []


@pytest.mark.parametrize(
    "subject",
    (
        ("Please download ((tests/test_pdf_files/one_page_pdf.pdf))"),
        ("Please download ((tests/test_pdf_files/ONE-PAGE PDF.PDF))"),
    ),
)
def test_upload_file_returns_error_if_placeholder_exists_in_subject(
    client_request,
    fake_uuid,
    service_one,
    mocker,
    subject,
):
    service_one["contact_link"] = "https://example.com"
    mocker.patch(
        "app.service_api_client.get_service_template",
        return_value={
            "data": create_template(
                template_id=fake_uuid,
                template_type="email",
                subject=subject,
            )
        },
    )
    mock_file_check_and_antivirus_scan = mocker.patch("app.document_download_api_client.file_check_and_antivirus_scan")
    mock_s3 = mocker.patch("app.s3_client.s3_template_email_file_upload_client.utils_s3upload")
    mock_post = mocker.patch("app.template_email_file_client.post")
    mock_template_update = mocker.patch("app.service_api_client.update_service_template")
    with open("tests/test_pdf_files/one_page_pdf.pdf", "rb") as file:
        page = client_request.post(
            "main.upload_template_email_files",
            service_id=SERVICE_ONE_ID,
            template_id=fake_uuid,
            _data={"file": file},
            _expected_status=200,
        )
    assert normalize_spaces(page.select_one(".govuk-error-message").text) == (
        "You cannot put a file in the subject of a template – "
        "remove ((tests/test_pdf_files/one_page_pdf.pdf)) or rename your file"
    )
    assert mock_file_check_and_antivirus_scan.call_args_list == []
    assert mock_template_update.call_args_list == []
    assert mock_s3.call_args_list == []
    assert mock_post.call_args_list == []


def test_upload_file_returns_error_if_file_fails_antivirus_check(
    client_request,
    fake_uuid,
    service_one,
    mocker,
):
    service_one["contact_link"] = "https://example.com"
    file_content = b"%PDF-1.4 seriously very very very bad malware content"
    file_object = io.BytesIO(file_content)
    filename = "simulate_antivirus_scan_failure.pdf"
    mocker.patch(
        "app.service_api_client.get_service_template",
        return_value={
            "data": create_template(
                template_id=fake_uuid,
                template_type="email",
                email_files=[],
            )
        },
    )

    mock_file_check_and_antivirus_scan = mocker.patch(
        "app.document_download_api_client.file_check_and_antivirus_scan",
        side_effect=DocumentDownloadError(message="File did not pass the virus scan", status_code=400),
    )
    mock_s3 = mocker.patch("app.s3_client.s3_template_email_file_upload_client.utils_s3upload")
    mock_post = mocker.patch("app.template_email_file_client.post")
    mock_template_update = mocker.patch("app.service_api_client.update_service_template")

    page = client_request.post(
        "main.upload_template_email_files",
        service_id=SERVICE_ONE_ID,
        template_id=fake_uuid,
        _data={"file": (file_object, filename)},
        _expected_status=200,
    )
    assert normalize_spaces(page.select_one(".govuk-error-message").text) == ("File did not pass the virus scan")
    assert mock_file_check_and_antivirus_scan.call_args_list == [
        call(service_id=service_one["id"], file_name=filename, file_bytes=file_content)
    ]
    assert mock_template_update.call_args_list == []
    assert mock_s3.call_args_list == []
    assert mock_post.call_args_list == []


def test_upload_file_returns_error_if_file_is_empty(
    client_request,
    fake_uuid,
    service_one,
    mock_get_service_email_template,
    mocker,
):
    service_one["contact_link"] = "https://example.com"
    mock_file_check_and_antivirus_scan = mocker.patch("app.document_download_api_client.file_check_and_antivirus_scan")
    with open("tests/text_files/empty.txt", "rb") as file:
        page = client_request.post(
            "main.upload_template_email_files",
            service_id=SERVICE_ONE_ID,
            template_id=fake_uuid,
            _data={"file": file},
            _expected_status=200,
        )
    assert normalize_spaces(page.select_one(".govuk-error-message").text) == (
        "Your file is empty – check your file and try again"
    )
    assert mock_file_check_and_antivirus_scan.call_args_list == []
