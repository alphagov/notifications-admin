import uuid
from itertools import repeat

import pytest
from flask import url_for

from tests import organisation_json
from tests.conftest import SERVICE_ONE_ID, SERVICE_TWO_ID, normalize_spaces

OS1, OS2, OS3, S1, S2, S3 = repeat(str(uuid.uuid4()), 6)

SAMPLE_DATA = {
    "organisations": [
        {
            "name": "org_1",
            "id": str(uuid.UUID(version=4, int=1)),
            "count_of_live_services": 1,
        },
        {
            "name": "org_2",
            "id": str(uuid.UUID(version=4, int=2)),
            "count_of_live_services": 2,
        },
        {
            "name": "org_3",
            "id": str(uuid.UUID(version=4, int=3)),
            "count_of_live_services": 0,
        },
    ],
    "services": [
        {
            "name": "org_service_1",
            "id": OS1,
            "restricted": False,
            "organisation": str(uuid.UUID(version=4, int=1)),
        },
        {
            "name": "org_service_2",
            "id": OS2,
            "restricted": False,
            "organisation": str(uuid.UUID(version=4, int=1)),
        },
        {
            "name": "org_service_3",
            "id": OS3,
            "restricted": True,
            "organisation": str(uuid.UUID(version=4, int=1)),
        },
        {
            "name": "service_1",
            "id": S1,
            "restricted": False,
            "organisation": None,
        },
        {
            "name": "service_2",
            "id": S2,
            "restricted": False,
            "organisation": None,
        },
        {
            "name": "service_3",
            "id": S3,
            "restricted": True,
            "organisation": None,
        },
    ],
}


@pytest.fixture
def mock_get_orgs_and_services(notify_admin, mocker):
    return mocker.patch("app.user_api_client.get_organisations_and_services_for_user", return_value=SAMPLE_DATA)


def test_your_services_should_show_your_services_page(
    client_request,
    mock_get_non_empty_organisations_and_services_for_user,
    mock_get_organisation,
    mock_get_organisation_by_domain,
):
    resp = client_request.get("main.your_services")
    page = resp.select_one("main#main-content")

    assert normalize_spaces(page.select_one("h1").text) == "Your organisations and services"
    org_list_items = page.select("nav ul")[0].select("li")
    service_list_items = page.select("nav ul")[1].select("li")
    trial_services_list_items = page.select("nav ul")[2].select("li")
    headings = page.select("main h2")

    assert len(org_list_items) == 3
    assert len(service_list_items) == 5

    assert normalize_spaces(headings[0].text) == "Organisations"

    # first org
    assert org_list_items[0].a.text == "Org 1"
    assert org_list_items[0].a["href"] == url_for(".organisation_dashboard", org_id=str(uuid.UUID(version=4, int=1)))
    assert normalize_spaces(org_list_items[0].select_one(".browse-list-hint").text) == "1 live service"

    # second org
    assert org_list_items[1].a.text == "Org 2"
    assert org_list_items[1].a["href"] == url_for(".organisation_dashboard", org_id=str(uuid.UUID(version=4, int=2)))
    assert normalize_spaces(org_list_items[1].select_one(".browse-list-hint").text) == "2 live services"

    # third org
    assert org_list_items[2].a.text == "Org 3"
    assert org_list_items[2].a["href"] == url_for(".organisation_dashboard", org_id=str(uuid.UUID(version=4, int=3)))
    assert normalize_spaces(org_list_items[2].select_one(".browse-list-hint").text) == "0 live services"

    # live services
    assert normalize_spaces(headings[1].text) == "Live services"

    assert service_list_items[0].a.text == "Service 1"
    assert service_list_items[0].a["href"] == url_for(".service_dashboard", service_id=SERVICE_TWO_ID)
    assert service_list_items[1].a.text == "Service 2"
    assert service_list_items[1].a["href"] == url_for(".service_dashboard", service_id=SERVICE_TWO_ID)
    assert service_list_items[2].a.text == "service one"
    assert service_list_items[2].a["href"] == url_for(
        ".service_dashboard", service_id=str(uuid.UUID(version=4, int=12345))
    )
    assert service_list_items[3].a.text == "service one (org 2)"
    assert service_list_items[3].a["href"] == url_for(
        ".service_dashboard", service_id=str(uuid.UUID(version=4, int=12345))
    )
    assert service_list_items[4].a.text == "service two (org 2)"
    assert service_list_items[4].a["href"] == url_for(
        ".service_dashboard", service_id=str(uuid.UUID(version=4, int=67890))
    )

    assert normalize_spaces(headings[2].text) == "Trial mode services"

    # trial services
    assert len(trial_services_list_items) == 3
    assert trial_services_list_items[0].a.text == "service three"
    assert trial_services_list_items[0].a["href"] == url_for(
        ".service_dashboard", service_id=str(uuid.UUID(version=4, int=99999))
    )
    assert trial_services_list_items[1].a.text == "service three"
    assert trial_services_list_items[1].a["href"] == url_for(
        ".service_dashboard", service_id=str(uuid.UUID(version=4, int=99999))
    )

    assert mock_get_organisation.call_args_list == []


def test_your_services_should_show_your_services_page_if_no_services(
    client_request,
    mock_get_orgs_and_services,
    mock_get_organisation,
    mock_get_organisation_services,
    mock_get_organisation_by_domain,
):
    mock_get_orgs_and_services.return_value = {"organisations": [], "services": []}
    page = client_request.get("main.your_services")

    links = page.select("main#main-content a")
    assert len(links) == 1
    add_service_link = links[0]
    assert normalize_spaces(page.select_one("h1").text) == "Your services"
    assert normalize_spaces(add_service_link.text) == "Add a new service"
    assert add_service_link["href"] == url_for("main.add_service")
    assert normalize_spaces(page.select("main p")) == "You are not a member of any services yet"
    assert page.select_one("main h2")["class"][0] == "govuk-visually-hidden"


@pytest.mark.parametrize(
    "organisation, expected_buttons",
    (
        (
            organisation_json(can_ask_to_join_a_service=True),
            [
                (
                    "Add a new service",
                    "main.add_service",
                ),
                (
                    "Join an existing service",
                    "main.join_service_choose_service",
                ),
            ],
        ),
        (
            organisation_json(can_ask_to_join_a_service=False),
            [
                (
                    "Add a new service",
                    "main.add_service",
                ),
            ],
        ),
        (
            None,
            [
                (
                    "Add a new service",
                    "main.add_service",
                ),
            ],
        ),
    ),
)
def test_your_services_should_show_join_service_button(
    client_request,
    mocker,
    mock_get_non_empty_organisations_and_services_for_user,
    organisation,
    expected_buttons,
):
    mocker.patch(
        "app.organisations_client.get_organisation_by_domain",
        return_value=organisation,
    )
    page = client_request.get("main.your_services")

    assert [
        (normalize_spaces(button.text), button["href"]) for button in page.select("main a.govuk-button--secondary")
    ] == [(text, url_for(endpoint)) for text, endpoint in expected_buttons]


@pytest.mark.parametrize(
    "orgs_and_services, expected_headings",
    (
        (
            {"organisations": [], "services": []},
            [
                "Platform admin",
                "Services",
            ],
        ),
        (
            SAMPLE_DATA,
            [
                "Platform admin",
                "Organisations",
                "Live services",
                "Trial mode services",
            ],
        ),
        (
            {
                "organisations": [],
                "services": [
                    {
                        "name": "Live service",
                        "id": OS2,
                        "restricted": False,
                        "organisation": None,
                    }
                ],
            },
            [
                "Platform admin",
                "Live services",
            ],
        ),
        (
            {
                "organisations": [],
                "services": [
                    {
                        "name": "Trial service",
                        "id": OS2,
                        "restricted": True,
                        "organisation": None,
                    }
                ],
            },
            [
                "Platform admin",
                "Trial mode services",
            ],
        ),
    ),
)
def test_your_services_should_show_organisations_link_for_platform_admin(
    client_request,
    platform_admin_user,
    mock_get_organisations,
    mock_get_orgs_and_services,
    mock_get_organisation_services,
    mock_get_service_and_organisation_counts,
    mock_get_organisation_by_domain,
    orgs_and_services,
    expected_headings,
):
    mock_get_orgs_and_services.return_value = orgs_and_services
    client_request.login(platform_admin_user)

    page = client_request.get("main.your_services")

    first_item = page.select_one(".browse-list-item")
    first_link = first_item.select_one("a")
    first_hint = first_item.select_one(".browse-list-hint")
    assert first_link.text == "All organisations"
    assert first_link["href"] == url_for("main.organisations")
    assert normalize_spaces(first_hint.text) == "3 organisations, 9,999 live services"

    assert [normalize_spaces(h2.text) for h2 in page.select("main h2")] == expected_headings


@pytest.mark.parametrize(
    "orgs_and_services, expected_headings, expected_h1",
    (
        (
            {"organisations": [], "services": []},
            [
                "Services",
            ],
            "Your services",
        ),
        (
            SAMPLE_DATA,
            [
                "Organisations",
                "Live services",
                "Trial mode services",
            ],
            "Your organisations and services",
        ),
        (
            {
                "organisations": [
                    {
                        "name": "org_1",
                        "id": str(uuid.UUID(version=4, int=1)),
                        "count_of_live_services": 1,
                    }
                ],
                "services": [],
            },
            ["Organisations", "Services"],
            "Your organisations and services",
        ),
        (
            {
                "organisations": [],
                "services": [
                    {
                        "name": "Live service",
                        "id": OS2,
                        "restricted": False,
                        "organisation": None,
                    }
                ],
            },
            [
                "Live services",
            ],
            "Your services",
        ),
        (
            {
                "organisations": [],
                "services": [
                    {
                        "name": "Trial service",
                        "id": OS2,
                        "restricted": True,
                        "organisation": None,
                    }
                ],
            },
            [
                "Trial mode services",
            ],
            "Your services",
        ),
    ),
)
def test_your_services_should_show_organisations_link_for_org_user(
    client_request,
    mock_get_organisations,
    mock_get_orgs_and_services,
    mock_get_organisation_services,
    mock_get_service_and_organisation_counts,
    mock_get_organisation_by_domain,
    orgs_and_services,
    expected_headings,
    expected_h1,
):
    mock_get_orgs_and_services.return_value = orgs_and_services

    page = client_request.get("main.your_services")

    assert normalize_spaces(page.select_one("h1").text) == expected_h1

    assert [normalize_spaces(h2.text) for h2 in page.select("main h2")] == expected_headings


def test_your_services_should_show_back_to_service_link(
    client_request,
    mock_get_orgs_and_services,
    mock_get_organisation,
    mock_get_organisation_services,
    mock_get_organisation_by_domain,
):
    resp = client_request.get("main.your_services")

    back_to_service_link = resp.select_one("div.navigation-service a")

    assert back_to_service_link["href"] == url_for("main.show_accounts_or_dashboard")
    assert back_to_service_link.text == "Back to service one"


def test_your_services_should_not_show_back_to_service_link_if_no_service_in_session(
    client_request,
    mock_get_orgs_and_services,
    mock_get_organisation,
    mock_get_organisation_services,
    mock_get_organisation_by_domain,
):
    with client_request.session_transaction() as session:
        session["service_id"] = None
    page = client_request.get("main.your_services")

    assert len(page.select(".navigation-service a")) == 0


def test_your_services_should_not_show_your_services_navigation_link_if_not_signed_in(
    client_request,
    mock_get_service,
):
    client_request.logout()

    with client_request.session_transaction() as session:
        session["service_id"] = SERVICE_ONE_ID
    page = client_request.get("main.sign_in")

    assert page.select_one("h1").text == "Sign in"  # We’re not signed in
    assert normalize_spaces(page.select_one(".govuk-service-navigation__list a:first-child").text) != "Your services"


@pytest.mark.parametrize(
    "active",
    (
        False,
        pytest.param(True, marks=pytest.mark.xfail(raises=AssertionError)),
    ),
)
def test_your_services_should_not_show_back_to_service_link_if_service_archived(
    client_request,
    service_one,
    mock_get_orgs_and_services,
    mock_get_organisation,
    mock_get_organisation_services,
    mock_get_organisation_by_domain,
    active,
):
    service_one["active"] = active
    with client_request.session_transaction() as session:
        session["service_id"] = service_one["id"]
    page = client_request.get("main.your_services")

    assert normalize_spaces(page.select_one("h1").text) == "Your organisations and services"
    assert page.select_one(".navigation-service a") is None


def test_should_not_show_back_to_service_if_user_doesnt_belong_to_service(
    client_request,
    fake_uuid,
    mock_get_service,
    service_two,
):
    mock_get_service.return_value = service_two
    expected_page_text = (
        # Page has no ‘back to’ link
        "You’re not allowed to see this page "
        "To check your permissions, speak to a member of your team who can manage settings, team and usage."
    )
    page = client_request.get(
        "main.view_template",
        service_id=mock_get_service.return_value["id"],
        template_id=fake_uuid,
        _expected_status=403,
        _test_page_title=False,
    )

    assert normalize_spaces(page.select_one("body > .govuk-width-container").text).startswith(
        normalize_spaces(expected_page_text)
    )


def test_should_show_your_services_navigation_link_if_user_belongs_to_service(
    client_request,
    fake_uuid,
    mock_get_service,
    mock_get_service_template,
    service_one,
):
    mock_get_service.return_value = service_one

    page = client_request.get(
        "main.view_template",
        service_id=mock_get_service.return_value["id"],
        template_id=fake_uuid,
        _test_page_title=False,
    )

    assert normalize_spaces(page.select_one(".govuk-service-navigation__list a:first-child").text) == "Your services"


def test_should_show_notification_banner_when_newly_activated_user(
    client_request,
    mocker,
    mock_get_orgs_and_services,
    api_user_active,
):
    api_user_active["current_session_id"] = str(uuid.UUID(int=1))
    mocker.patch("app.user_api_client.get_user", return_value=api_user_active)
    mock_get_orgs_and_services.return_value = {"organisations": [], "services": []}
    mocker.patch(
        "app.organisations_client.get_organisation_by_domain",
        return_value=organisation_json(can_ask_to_join_a_service=True),
    )

    with client_request.session_transaction() as session:
        session["user_details"] = {"email_address": api_user_active["email_address"], "id": api_user_active["id"]}
        # user's only just created their account so no session in the cookie
        session.pop("current_session_id", None)

    page = client_request.post(
        "main.verify",
        _data={"sms_code": "12345"},
        _follow_redirects=True,
    )
    banner = page.select(".banner--default")
    banner_title = page.select_one(".banner-title")

    assert len(banner) == 1
    assert normalize_spaces(banner_title.text) == "You have created a GOV.UK Notify account"
