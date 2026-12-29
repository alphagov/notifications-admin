from flask import redirect, render_template, request, session, url_for

from app import user_api_client
from app.main import main
from app.main.forms import TextNotReceivedForm
from app.models.user import User
from app.utils.login import (
    get_user_id_and_email_address_from_session_keys,
)


@main.route("/resend-email-verification")
def resend_email_verification():
    if "registration_email" not in session:
        return redirect(url_for("main.sign_in"))
    user = User.from_email_address(session["registration_email"]["email"])
    user.send_verify_email()
    return render_template("views/resend-email-verification.html", email=user.email_address)


@main.route("/text-not-received", methods=["GET", "POST"])
@get_user_id_and_email_address_from_session_keys(confirmed_email_address_required=True)
def check_and_resend_text_code(user_id, email_address):
    user = User.from_email_address(email_address)
    redirect_url = request.args.get("next")

    if user.state == "active":
        # this is a verified user and therefore redirect to page to request resend without edit mobile
        return render_template("views/verification-not-received.html", redirect_url=redirect_url)

    form = TextNotReceivedForm(mobile_number=user.mobile_number)
    if form.validate_on_submit():
        user.send_verify_code(to=form.mobile_number.data)
        user.update(mobile_number=form.mobile_number.data)
        return redirect(url_for(".verify", next=redirect_url))

    return render_template("views/text-not-received.html", form=form)


@main.route("/send-new-code", methods=["GET"])
@get_user_id_and_email_address_from_session_keys(confirmed_email_address_required=True)
def check_and_resend_verification_code(user_id, email_address):
    user = User.from_email_address(email_address)
    user.send_verify_code()
    redirect_url = request.args.get("next")
    if user.state == "pending":
        return redirect(url_for("main.verify", next=redirect_url))
    else:
        return redirect(url_for("main.two_factor_sms", next=redirect_url))


@main.route("/email-not-received", methods=["GET"])
@get_user_id_and_email_address_from_session_keys(confirmed_email_address_required=False)
def email_not_received(user_id, email_address):
    # user login from two-factor-sms refactor does not need to see the two-factor-sms details on page
    user = User.from_email_address(email_address)
    login_via_sms = user.sms_auth

    redirect_url = request.args.get("next")
    return render_template("views/email-not-received.html", redirect_url=redirect_url, login_via_sms=login_via_sms)


@main.route("/send-new-email-token", methods=["GET"])
@get_user_id_and_email_address_from_session_keys(confirmed_email_address_required=False)
def resend_email_link(user_id, email_address):
    user_api_client.send_verify_code(user_id, "email", None)
    session.pop("user_details", None)
    session.pop("registration_email", None)
    return redirect(url_for("main.two_factor_email_sent", email_resent=True))
