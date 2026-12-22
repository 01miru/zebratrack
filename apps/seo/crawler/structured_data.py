"""Odczyt danych strukturalnych z HTML strony: JSON-LD ścisłym parserem JSON, mikrodane biblioteką extruct."""

import json
import logging
import re
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field
from typing import Any

logger = logging.getLogger(__name__)
SCHEMA_PREFIX_RE = re.compile(r"^(?:https?://(?:www\.)?schema\.org/|schema:)", re.IGNORECASE)
JSONLD_TYPE = "application/ld+json"
MAX_TYPES = 30
MAX_TYPE_LENGTH = 100
MAX_ERROR_LENGTH = 200
# Google wymaga nazwy produktu i co najmniej jednego z tych pól.
PRODUCT_DETAILS = ("offers", "review", "aggregateRating")


@dataclass(frozen=True)
class StructuredData:
    """Dane strukturalne strony.

    Attributes:
        jsonld_types: Unikalne typy z JSON-LD (także zagnieżdżone), bez prefiksu schema.org.
        microdata_types: Unikalne typy z mikrodanych, jak wyżej.
        jsonld_invalid: Liczba bloków JSON-LD, których nie da się odczytać.
        jsonld_error: Opis błędu pierwszego z tych bloków.
        product_missing: Pola, których brakuje co najmniej jednemu produktowi z JSON-LD.
        structured_incomplete: Czy części danych nie udało się sprawdzić (przycięty HTML, błąd odczytu mikrodanych).
    """

    jsonld_types: list[str] = field(default_factory=list)
    microdata_types: list[str] = field(default_factory=list)
    jsonld_invalid: int = 0
    jsonld_error: str = ""
    product_missing: list[str] = field(default_factory=list)
    structured_incomplete: bool = False


def as_list(value: Any) -> list[Any]:
    """Zwraca listę bez zmian, a pojedynczą wartość jako listę jednoelementową."""
    return value if isinstance(value, list) else [value]


def storable(text: str) -> str:
    """Usuwa znaki, których nie przyjmuje PostgreSQL: NUL i pojedyncze surogaty (JSON dopuszcza oba)."""
    return text.replace("\x00", "").encode("utf-8", "ignore").decode("utf-8")


def type_names(value: Any) -> list[str]:
    """Nazwy typów (jeden albo lista) bez prefiksu schema.org; pomija wartości, które nie są tekstem."""
    names = (SCHEMA_PREFIX_RE.sub("", storable(item).strip()) for item in as_list(value) if type(item) is str)
    return [name[:MAX_TYPE_LENGTH] for name in names if name]


def unique_types(names: Iterable[str]) -> list[str]:
    """Unikalne typy w kolejności wystąpienia, najwyżej `MAX_TYPES`."""
    return list(dict.fromkeys(names))[:MAX_TYPES]


def jsonld_type_names(data: Any) -> Iterator[str]:
    """Typy ze wszystkich poziomów JSON-LD (bez `@context`, gdzie `@type` opisuje słownik, a nie dane).

    Bez rekurencji, żeby głęboko zagnieżdżone dane nie przekroczyły jej limitu.
    """
    stack = [data]
    while stack:
        node = stack.pop()
        if isinstance(node, list):
            stack.extend(reversed(node))
        elif isinstance(node, dict):
            yield from type_names(node.get("@type"))
            stack.extend(reversed([value for key, value in node.items() if key != "@context"]))


def microdata_type_names(item: Any) -> Iterator[str]:
    """Typy elementu mikrodanych (wynik extruct) i elementów zagnieżdżonych w jego właściwościach."""
    if not isinstance(item, dict):
        return
    yield from type_names(item.get("type"))
    for values in item.get("properties", {}).values():
        for value in as_list(values):
            yield from microdata_type_names(value)


def product_fields(items: list[Any]) -> list[set[str]]:
    """Niepuste pola każdego produktu z najwyższego poziomu i z `@graph`.

    Węzły o tym samym `@id` opisują jeden produkt (np. dane z dwóch wtyczek), więc ich pola są łączone.
    """
    nodes = [node for item in items if isinstance(item, dict) for node in (item, *as_list(item.get("@graph")))]
    products: dict[str | int, set[str]] = {}
    for index, node in enumerate(nodes):
        if isinstance(node, dict) and "Product" in type_names(node.get("@type")):
            node_id = node.get("@id")
            key = node_id if isinstance(node_id, str) and node_id else index
            products.setdefault(key, set()).update(name for name, value in node.items() if value)
    return list(products.values())


def missing_product_fields(items: list[Any]) -> list[str]:
    """Pola, których brakuje produktom z najwyższego poziomu i z `@graph`.

    Produkty zagnieżdżone (np. `itemReviewed`, `isRelatedTo`) bywają celowo skrótowe, więc ich nie sprawdzamy.
    """
    products = product_fields(items)
    missing = []
    if any("name" not in fields for fields in products):
        missing.append("name")
    if any(fields.isdisjoint(PRODUCT_DETAILS) for fields in products):
        missing.append("/".join(PRODUCT_DETAILS))
    return missing


def reject_constant(name: str) -> None:
    """Odrzuca `NaN` i `Infinity`, które `json.loads` domyślnie przyjmuje, a których JSON nie dopuszcza."""
    raise ValueError(f"Invalid JSON constant: {name}")


def is_jsonld(script: Any) -> bool:
    """Czy atrybut `type` skryptu oznacza JSON-LD (bez względu na wielkość liter i parametry, np. `charset`)."""
    return script.get("type", "").split(";", 1)[0].strip().lower() == JSONLD_TYPE


def cut_off_script(tree: Any) -> Any:
    """Skrypt, na którym kończy się przycięty dokument (może być niedomknięty), albo None."""
    last = tree.xpath("(descendant-or-self::*)[last()]")[0]
    return last if last.tag == "script" and not last.tail else None


def read_jsonld(tree: Any, *, truncated: bool) -> tuple[list[Any], list[str]]:
    """Zwraca (elementy JSON-LD, opisy błędów składni).

    Bloki czyta ścisły parser JSON, a nie extruct, który po cichu naprawia błędy (np. zbędne przecinki).
    Błąd w bloku przeciętym limitem rozmiaru strony nie jest zgłaszany.
    """
    cut_off = cut_off_script(tree) if truncated else None
    items: list[Any] = []
    errors: list[str] = []
    for script in filter(is_jsonld, tree.iter("script")):
        text = (script.text or "").strip()
        if not text:
            continue
        try:
            items.extend(as_list(json.loads(text, parse_constant=reject_constant)))
        except (ValueError, RecursionError) as exc:
            if script is not cut_off:
                errors.append(str(exc)[:MAX_ERROR_LENGTH])
    return items, errors


def read_microdata_types(tree: Any) -> list[str] | None:
    """Zwraca typy z mikrodanych albo None, gdy extruct nie potrafi ich odczytać (np. zbyt głębokie zagnieżdżenie)."""
    import extruct

    try:
        # Bez base_url extruct nie parsuje adresów z atrybutów, więc niepoprawny adres nie powoduje wyjątku.
        items = extruct.extract(tree, syntaxes=["microdata"])["microdata"]
        return unique_types(name for item in items for name in microdata_type_names(item))
    except Exception:  # mikrodane to dodatek: ich błąd nie może skasować reszty audytu strony
        logger.warning("Nie udało się odczytać mikrodanych.", exc_info=True)
        return None


def load_parsers() -> None:
    """Importuje biblioteki parserów; rzuca ImportError, gdy nie są zainstalowane.

    Pozostałe funkcje importują je dopiero przy użyciu, bo extruct ładuje rdflib i inne duże moduły,
    niepotrzebne procesom WWW. Komenda crawla wywołuje tę funkcję na starcie, żeby wykryć brak od razu.
    """
    import extruct  # noqa: F401
    import lxml.html  # noqa: F401


def parse_structured_data(html: str, *, truncated: bool = False) -> StructuredData:
    """Zwraca dane strukturalne z HTML strony; `truncated` oznacza HTML przycięty do limitu rozmiaru."""
    import lxml.html
    from lxml.etree import ParserError

    try:
        # Bajty, bo lxml odrzuca tekst z deklaracją kodowania (`<?xml version="1.0" encoding="utf-8"?>` w XHTML).
        tree = lxml.html.fromstring(html.encode(errors="replace"), parser=lxml.html.HTMLParser(encoding="utf-8"))
    except ParserError:  # pusty dokument
        return StructuredData(structured_incomplete=truncated)
    items, errors = read_jsonld(tree, truncated=truncated)
    microdata_types = read_microdata_types(tree)
    return StructuredData(
        jsonld_types=unique_types(jsonld_type_names(items)),
        microdata_types=microdata_types or [],
        jsonld_invalid=len(errors),
        jsonld_error=errors[0] if errors else "",
        product_missing=missing_product_fields(items),
        structured_incomplete=truncated or microdata_types is None,
    )
