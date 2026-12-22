"""Odczyt danych SEO z HTML strony (parser z biblioteki standardowej, odporny na niepoprawny HTML)."""

from dataclasses import dataclass
from html.parser import HTMLParser
from urllib.parse import urljoin

# Treść tych znaczników nie jest liczona jako tekst strony.
HIDDEN_TAGS = frozenset({"head", "script", "style", "noscript", "template", "svg", "iframe"})
# Elementy powtarzalne na każdej stronie (menu, nagłówek, stopka) - pomijane w liczbie słów.
BOILERPLATE_TAGS = frozenset({"header", "nav", "footer", "aside"})
TEXT_LIMIT = 500


@dataclass(frozen=True)
class PageData:
    """Dane SEO odczytane z HTML strony."""

    title: str = ""
    meta_description: str = ""
    noindex: bool = False
    canonical: str = ""
    lang: str = ""
    h1: str = ""
    h1_count: int = 0
    word_count: int = 0
    images_total: int = 0
    images_missing_alt: int = 0


def clean(parts: list[str], limit: int = TEXT_LIMIT) -> str:
    """Skleja fragmenty tekstu, normalizuje białe znaki i przycina do limitu."""
    return " ".join(" ".join(parts).split())[:limit]


def robots_noindex(value: str) -> bool:
    """Czy dyrektywy robots (meta albo X-Robots-Tag) wykluczają indeksowanie."""
    directives = {item.strip().lower() for item in value.replace(";", ",").split(",")}
    return bool(directives & {"noindex", "none"}) or any(item.endswith(": noindex") for item in directives)


class PageParser(HTMLParser):
    """Zbiera tytuł, meta description i robots, canonical, język, nagłówki H1, obrazy i liczbę słów.

    Liczba słów pomija treść niewidoczną (skrypty, style) oraz nagłówek, menu i stopkę strony.
    """

    def __init__(self, base_url: str) -> None:
        super().__init__(convert_charrefs=True)
        self.base_url = base_url
        self.title: list[str] = []
        self.h1: list[str] = []
        self.meta_description = ""
        self.canonical = ""
        self.lang = ""
        self.noindex = False
        self.h1_count = 0
        self.words = 0
        self.images_total = 0
        self.images_missing_alt = 0
        self.in_title = False
        self.title_seen = False
        self.in_h1 = False
        self.hidden_depth = 0
        self.boilerplate_depth = 0
        self.start_handlers = {
            "html": self.start_html,
            "title": self.start_title,
            "meta": self.start_meta,
            "link": self.start_link,
            "h1": self.start_h1,
            "img": self.start_img,
        }

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        """Obsługuje znacznik otwierający."""
        values = {name.lower(): value or "" for name, value in attrs}
        if tag in HIDDEN_TAGS:
            self.hidden_depth += 1
        elif tag in BOILERPLATE_TAGS:
            self.boilerplate_depth += 1
        handler = self.start_handlers.get(tag)
        if handler:
            handler(values)

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        """Znacznik samozamykający (np. `<img/>`): bez zmiany głębokości zagnieżdżenia."""
        handler = self.start_handlers.get(tag)
        if handler and tag not in ("title", "h1"):
            handler({name.lower(): value or "" for name, value in attrs})

    def handle_endtag(self, tag: str) -> None:
        """Obsługuje znacznik zamykający."""
        if tag in HIDDEN_TAGS and self.hidden_depth:
            self.hidden_depth -= 1
        elif tag in BOILERPLATE_TAGS and self.boilerplate_depth:
            self.boilerplate_depth -= 1
        elif tag == "title":
            self.in_title = False
        elif tag == "h1":
            self.in_h1 = False

    def handle_data(self, data: str) -> None:
        """Zbiera tekst tytułu, pierwszego H1 i liczy słowa widocznej treści."""
        if self.in_title:
            self.title.append(data)
        if self.in_h1 and self.h1_count == 1:
            self.h1.append(data)
        if not self.hidden_depth and not self.boilerplate_depth:
            self.words += len(data.split())

    def start_html(self, values: dict[str, str]) -> None:
        """Język strony z atrybutu `lang`."""
        self.lang = self.lang or values.get("lang", "").strip()[:16]

    def start_title(self, values: dict[str, str]) -> None:
        """Tylko pierwszy `<title>` (kolejne, np. w SVG, ignorujemy)."""
        self.in_title = not self.title_seen
        self.title_seen = True

    def start_meta(self, values: dict[str, str]) -> None:
        """Meta description i dyrektywy robots (także dla Googlebota)."""
        name = values.get("name", "").lower()
        content = values.get("content", "")
        if name == "description" and not self.meta_description:
            self.meta_description = clean([content], 1000)
        elif name in ("robots", "googlebot") and robots_noindex(content):
            self.noindex = True

    def start_link(self, values: dict[str, str]) -> None:
        """Pierwszy `<link rel="canonical">` jako adres bezwzględny."""
        if "canonical" in values.get("rel", "").lower().split() and values.get("href") and not self.canonical:
            self.canonical = urljoin(self.base_url, values["href"].strip())[:2048]

    def start_h1(self, values: dict[str, str]) -> None:
        """Liczy nagłówki H1."""
        self.h1_count += 1
        self.in_h1 = True

    def start_img(self, values: dict[str, str]) -> None:
        """Liczy obrazy i obrazy bez atrybutu alt (pomija piksele śledzące 1x1).

        Pusty `alt=""` to poprawne oznaczenie obrazu dekoracyjnego (WCAG), więc nie jest liczony jako brak.
        """
        if values.get("width") == "1" and values.get("height") == "1":
            return
        self.images_total += 1
        if "alt" not in values:
            self.images_missing_alt += 1

    def result(self) -> PageData:
        """Zwraca zebrane dane."""
        return PageData(
            title=clean(self.title),
            meta_description=self.meta_description,
            noindex=self.noindex,
            canonical=self.canonical,
            lang=self.lang,
            h1=clean(self.h1),
            h1_count=self.h1_count,
            word_count=self.words,
            images_total=self.images_total,
            images_missing_alt=self.images_missing_alt,
        )


def parse_page(html: str, base_url: str) -> PageData:
    """Zwraca dane SEO z HTML strony o adresie `base_url`."""
    parser = PageParser(base_url)
    parser.feed(html)
    parser.close()
    return parser.result()
