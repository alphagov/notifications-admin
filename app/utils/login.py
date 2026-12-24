from functools import wraps

from cryptography.fernet import Fernet, InvalidToken
from flask import current_app, flash, redirect, request, session, url_for

from app.models.user import User


def get_user_id_and_email_address_from_session_keys(*, confirmed_email_address_required: bool):

    keys = {"user_details"}

    if not confirmed_email_address_required:
        keys |= {"registration_email"}

    def _get_user_id_and_email_address_from_session_keys(f):
        @wraps(f)
        def wrapped(*args, **kwargs):
            for key in keys:
                if key in session:
                    return f(
                        *args,
                        **kwargs,
                        user_id=session[key]["id"],
                        email_address=session[key]["email"],
                    )

            return redirect(url_for("main.sign_in"))

        return wrapped

    return _get_user_id_and_email_address_from_session_keys


def log_in_user(user_id):
    try:
        user = User.from_id(user_id)
        # the user will have a new current_session_id set by the API - store it in the cookie for future requests
        session["current_session_id"] = user.current_session_id
        # Check if coming from new password page
        if "new_password" in session.get("user_details", {}):
            try:
                user.update_password(decrypt_new_password(session["user_details"]["new_password"]))
            except InvalidToken:
                current_app.logger.warning(
                    "Error during new password decryption for user id %s",
                    user_id,
                )
                flash("There was a problem with your password. Please try again.")
                return redirect(url_for("main.sign_in"))

        user.activate()
        user.login()
    finally:
        # get rid of anything in the session that we don't expect to have been set during register/sign in flow
        session.pop("user_details", None)
        session.pop("file_uploads", None)

    return redirect_when_logged_in()


def redirect_when_logged_in():
    next_url = request.args.get("next")
    if next_url and is_safe_redirect_url(next_url):
        return redirect(next_url)

    return redirect(url_for("main.show_accounts_or_dashboard"))


def redirect_if_logged_in(f):
    from app import current_user

    @wraps(f)
    def wrapped(*args, **kwargs):
        if current_user and current_user.is_authenticated:
            return redirect_when_logged_in()
        else:
            return f(*args, **kwargs)

    return wrapped


# see https://stackoverflow.com/questions/60532973/how-do-i-get-a-is-safe-url-function-to-use-with-flask-and-how-does-it-work
def is_safe_redirect_url(target):
    from urllib.parse import urljoin, urlparse

    host_url = urlparse(request.host_url)
    redirect_url = urlparse(urljoin(request.host_url, target))
    return redirect_url.scheme in ("http", "https") and host_url.netloc == redirect_url.netloc


def encrypt_new_password(new_password: str) -> bytes:
    fernet = Fernet(current_app.config["NEW_PASSWORD_ENCRYPTION_KEY"].encode("utf-8"))
    return fernet.encrypt(new_password.encode(encoding="utf-8"))


def decrypt_new_password(new_password: bytes) -> str:
    fernet = Fernet(current_app.config["NEW_PASSWORD_ENCRYPTION_KEY"].encode("utf-8"))
    return fernet.decrypt(new_password).decode(encoding="utf-8")
