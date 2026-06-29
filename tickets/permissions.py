def get_role(user):
    profile = getattr(user, 'profile', None)
    return profile.role if profile else None


def is_admin(user):
    profile = getattr(user, 'profile', None)
    return bool(profile and profile.is_admin())


def is_moderator(user):
    profile = getattr(user, 'profile', None)
    return bool(profile and profile.is_moderator())


def can_view(user, ticket):
    if not user.is_authenticated:
        return False
    return ticket.author_id == user.id or is_moderator(user)


def can_edit(user, ticket):
    if is_admin(user):
        return True
    if ticket.author_id != user.id:
        return False
    return ticket.is_editable()


def can_change_status(user, ticket):
    return is_moderator(user)


def can_comment(user, ticket):
    return can_view(user, ticket)


def can_delete(user, ticket):
    return is_admin(user)
