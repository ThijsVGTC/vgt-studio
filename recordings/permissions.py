def can_edit_signbank(user):
    if not user.is_authenticated:
        return False

    email = (user.email or "").strip().lower()

    return user.is_staff or email.endswith("@vgtc.be")