from flask import (
    Blueprint,
    render_template,
    redirect,
    flash,
    request,
    url_for,
    session,
    current_app,
)
import secrets

from ..forms import ApiKeyForm
from ..models import ApiKey
from ..auth import auth_required

from flowapp import db

api_keys = Blueprint("api_keys", __name__, template_folder="templates")


@api_keys.route("/", methods=["GET"])
@auth_required
def all():
    """
    Show user api keys
    :return: page with keys
    """
    keys = ApiKey.get_by_user_id(session["user_id"])
    return render_template("pages/api_key.html", keys=keys)


@api_keys.route("/add", methods=["GET", "POST"])
@auth_required
def add():
    """
    Add new ApiKey
    :return: form or redirect to list of keys
    """
    generated = secrets.token_hex(24)
    form = ApiKeyForm(request.form, key=generated)

    if request.method == "POST" and form.validate():
        model = ApiKey(
            machine=form.machine.data,
            key=form.key.data,
            expires=form.expires.data,
            readonly=form.readonly.data,
            comment=form.comment.data,
            user_id=session["user_id"],
            org_id=session["user_org_id"],
        )

        db.session.add(model)
        db.session.commit()
        flash("NewKey saved", "alert-success")

        return redirect(url_for("api_keys.all"))
    else:
        for field, errors in form.errors.items():
            for error in errors:
                current_app.logger.debug("Error in the %s field - %s" % (getattr(form, field).label.text, error))

    return render_template("forms/api_key.html", form=form, generated_key=generated)


@api_keys.route("/delete/<int:key_id>", methods=["POST"])
@auth_required
def delete(key_id):
    """
    Delete api_key and machine. User can delete only own keys.
    :param key_id: integer
    """
    model = db.session.get(ApiKey, key_id)
    if model and model.user_id == session["user_id"]:
        db.session.delete(model)
        db.session.commit()
        flash("Key deleted", "alert-success")
    else:
        flash("You can't delete this key!", "alert-danger")

    return redirect(url_for("api_keys.all"))
