from collections.abc import Mapping

from fido2 import cbor
from fido2.server import Fido2Server
from fido2.webauthn import (
    AuthenticatorData,
    CollectedClientData,
    PublicKeyCredentialUserEntity,
    UserVerificationRequirement,
)
from flask import abort, current_app, flash, redirect, request, session, url_for

from app import current_user
from app.main import main
from app.models.user import User
from app.models.webauthn_credential import RegistrationError, WebAuthnCredential
from app.notify_client.user_api_client import user_api_client
from app.utils.login import get_user_id_and_email_address_from_session_keys, log_in_user
from app.utils.user import user_is_logged_in


@main.route("/webauthn/register")
@user_is_logged_in
def webauthn_begin_register():
    if not current_user.can_use_webauthn:
        abort(403)

    server: Fido2Server = current_app.webauthn_server  # type: ignore[attr-defined]

    registration_data, state = server.register_begin(
        PublicKeyCredentialUserEntity(
            id=bytes(current_user.id, "utf-8"),
            name=current_user.email_address,
            display_name=current_user.name,
        ),
        credentials=current_user.webauthn_credentials.as_cbor,
        user_verification=UserVerificationRequirement.DISCOURAGED,  # don't ask for PIN
        authenticator_attachment=None,
    )

    session["webauthn_registration_state"] = state
    return cbor.encode(registration_data)


@main.route("/webauthn/register", methods=["POST"])
@user_is_logged_in
def webauthn_complete_register():
    if "webauthn_registration_state" not in session:
        return cbor.encode("No registration in progress"), 400

    try:
        credential = WebAuthnCredential.from_registration(
            session.pop("webauthn_registration_state"),
            cbor.decode(request.get_data()),
        )
    except RegistrationError as e:
        current_app.logger.info(
            "User %s could not register a new webauthn token - %s",
            current_user.id,
            e,
            extra={"user_id": current_user.id},
        )
        abort(400)

    current_user.create_webauthn_credential(credential)
    current_user.update(auth_type="webauthn_auth")

    flash(
        "Registration complete. Next time you sign in to Notify you’ll be asked to use your security key.",
        "default_with_tick",
    )

    return cbor.encode("")


@main.route("/webauthn/authenticate", methods=["GET"])
@get_user_id_and_email_address_from_session_keys(confirmed_email_address_required=True)
def webauthn_begin_authentication(user_id, email_address):
    """
    Initiate the authentication flow. This is called after the user clicks the "Check security key" button.

    1. Get the user's credentials out of the database to present to the browser. The browser will only let you use a
    credential in that list.
    2. Call webauthn_server.authenticate_begin. This returns the authentication data, which includes the challenge and
    the origin domain to authenticate with. This also returns the state, which we store in the cookie so we can ensure
    the challenge is correct in webauthn_complete_authentication
    """
    # get user from session
    user_to_login = User.from_id(user_id)

    if not user_to_login.webauthn_auth:
        abort(403)

    server: Fido2Server = current_app.webauthn_server  # type: ignore[attr-defined]

    authentication_data, state = server.authenticate_begin(
        credentials=user_to_login.webauthn_credentials.as_cbor,
        user_verification=UserVerificationRequirement.DISCOURAGED,  # don't ask for PIN
    )
    session["webauthn_authentication_state"] = state
    return cbor.encode(authentication_data)


@main.route("/webauthn/authenticate", methods=["POST"])
@get_user_id_and_email_address_from_session_keys(confirmed_email_address_required=True)
def webauthn_complete_authentication(user_id, email_address):
    """
    Complete the authentication flow. This is called after the user taps on their security key.

    1. Try verifying the signed challenge returned from the browser with each public key we have in the database for
    that user.
    2. If succesful, log the user in, setting up the session etc. Then return the URL they should be redirected to.
    """
    user_to_login = User.from_id(user_id)

    webauthn_credential_used_for_login = _verify_webauthn_authentication(user_to_login)
    redirect = _complete_webauthn_login_attempt(user_to_login, webauthn_credential_used_for_login.id)

    return cbor.encode({"redirect_url": redirect.location}), 200


def _verify_webauthn_authentication(user):
    """
    Check that the presented security key is valid, has signed the right challenge, and belongs to the user
    we're trying to log in.
    """
    state = session.pop("webauthn_authentication_state")
    request_data = cbor.decode(request.get_data())

    try:
        if not isinstance(request_data, Mapping):  # type narrowing
            raise ValueError("Decoded request data is not a Mapping")

        server: Fido2Server = current_app.webauthn_server  # type: ignore[attr-defined]

        attested_credential_data = server.authenticate_complete(
            state=state,
            credentials=user.webauthn_credentials.as_cbor,
            credential_id=request_data["credentialId"],
            client_data=CollectedClientData(request_data["clientDataJSON"]),
            auth_data=AuthenticatorData(request_data["authenticatorData"]),
            signature=request_data["signature"],
        )

        # find the cred used - Fido2Server returns the attested credential that it matched with the login request,
        # so we have to then compare that to all the users creds to find the one that they used to login
        webauthn_credential_used_for_login = next(
            webauthn_credential
            for webauthn_credential in user.webauthn_credentials
            if webauthn_credential.to_credential_data() == attested_credential_data
        )
        return webauthn_credential_used_for_login

    except ValueError as exc:
        # We don't expect to reach this case in normal situations - normally errors (such as using the wrong
        # security key) will be caught in the browser inside `window.navigator.credentials.get`, and the js will
        # error first meaning it doesn't send the POST request to this method. If this method is called but the key
        # couldn't be authenticated, something went wrong along the way, probably:
        # * The browser didn't implement the webauthn standard correctly, and let something through it shouldn't have
        # * The key itself is in some way corrupted, or of lower security standard
        current_app.logger.info(
            "User %s could not sign in using their webauthn token - %s", user.id, exc, extra={"user_id": user.id}
        )
        user.complete_webauthn_login_attempt(is_successful=False)
        abort(403)


def _complete_webauthn_login_attempt(user, webauthn_credential_id_used_for_login):
    """
    * check the user hasn't gone over their max logins
    * check that the user's email is validated
    * if succesful, update current_session_id, log in date, and then redirect
    """
    redirect_url = request.args.get("next")

    # normally API handles this when verifying an sms or email code but since the webauthn logic happens in the
    # admin we need a separate call that just finalises the login in the database
    logged_in, _ = user.complete_webauthn_login_attempt(webauthn_credential_id=webauthn_credential_id_used_for_login)
    if not logged_in:
        # user account is locked as too many failed logins
        abort(403)

    if user.email_needs_revalidating:
        user_api_client.send_verify_code(user.id, "email", None, redirect_url)
        return redirect(url_for(".revalidate_email_sent", next=redirect_url))

    return log_in_user(user.id)
