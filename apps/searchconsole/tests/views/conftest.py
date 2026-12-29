import pytest
from django.contrib.auth.models import Permission, User


@pytest.fixture
def staff(client, db):
    """Zalogowany użytkownik panelu bez uprawnień; `staff("codename")` nadaje uprawnienie."""
    user = User.objects.create_user("staff", password="x", is_staff=True)
    client.force_login(user)

    def grant(codename):
        user.user_permissions.add(Permission.objects.get(codename=codename))

    return grant
