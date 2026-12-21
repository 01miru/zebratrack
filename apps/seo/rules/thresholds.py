"""Progi reguł audytu SEO (jedno miejsce do strojenia)."""

# Tytuł w wynikach Google mieści ok. 580 px, czyli zwykle 50-60 znaków.
TITLE_MAX = 60
TITLE_MIN = 30
# Google przycina opis w okolicy 155-160 znaków; krótszy niż ~70 zwykle nie opisuje strony.
META_MAX = 160
META_MIN = 70
# Długość ścieżki adresu (bez domeny), powyżej której adres jest nieczytelny w wynikach i trudny do udostępnienia.
URL_PATH_MAX = 115
# Minimalna liczba słów treści strony (bez nagłówka, menu, stopki, skryptów).
MIN_WORDS = 150
