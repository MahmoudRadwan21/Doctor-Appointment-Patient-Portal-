from functools import wraps

from flask import abort, redirect, session, url_for


def role_required(*roles):
    def decorator(view):
        @wraps(view)
        def wrapper(*args, **kwargs):
            if "user_id" not in session:
                return redirect(url_for("auth.login"))
            if session.get("role") not in roles:
                abort(403)
            return view(*args, **kwargs)
        wrapper.allowed_roles = (roles,) if isinstance(roles, str) else tuple(roles)
        return wrapper
    return decorator