from apps.searchconsole.models import SearchConsoleProperty
from apps.searchconsole.services import UnlinkPropertyService


def test_unlinks_property(linked):
    UnlinkPropertyService.call(linked)
    assert not SearchConsoleProperty.objects.exists()
