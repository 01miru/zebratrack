import pytest

from apps.searchconsole.models import LinkImport, LinkRow
from apps.searchconsole.services import ImportLinksService, LinkImportError

from ..conftest import ORIGIN


def test_saves_rows_in_file_order(linked):
    saved = ImportLinksService.call(linked, "sites", b"Site,Links,Pages\nz.pl,9,2\na.pl,3,1\n?,1,1\n")
    assert (saved.property, saved.kind, saved.row_count, saved.skipped_count) == (linked, "sites", 2, 1)
    assert list(saved.rows.values_list("value", "links", "related")) == [("z.pl", 9, 2), ("a.pl", 3, 1)]


def test_new_import_replaces_only_same_kind(linked):
    ImportLinksService.call(linked, "sites", b"a.pl,1,1")
    ImportLinksService.call(linked, "latest", b"https://a.pl/")
    ImportLinksService.call(linked, "sites", b"b.pl,1,1")
    assert set(LinkRow.objects.values_list("value", flat=True)) == {"https://a.pl/", "b.pl"}


def test_invalid_file_keeps_previous_import(linked):
    ImportLinksService.call(linked, "sites", b"a.pl,1,1")
    with pytest.raises(LinkImportError):
        ImportLinksService.call(linked, "sites", b"nie ten plik")
    assert LinkRow.objects.get().value == "a.pl"


@pytest.mark.parametrize(("kind", "numbers"), [("pages", "5,2"), ("internal", "5")])
def test_target_pages_must_belong_to_property(linked, kind, numbers):
    with pytest.raises(LinkImportError, match="innej witryny"):
        ImportLinksService.call(linked, kind, f"https://obcy.test/,{numbers}".encode())
    assert not LinkImport.objects.exists()
    assert ImportLinksService.call(linked, kind, f"{ORIGIN}/,{numbers}".encode()).row_count == 1
