from urllib.parse import urlencode

import pytest
from django.http import QueryDict


@pytest.fixture
def form(payload):
    """Fabryka QueryDict, takiego jak `request.POST` przekazywany do serwisu przez widok."""

    def make(**fields):
        return QueryDict(urlencode(payload(**fields)))

    return make
