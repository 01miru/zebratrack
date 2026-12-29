"""Zakresy dat synchronizacji danych Search Console."""

from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

# Google liczy dni w czasie pacyficznym.
GOOGLE_TIME_ZONE = ZoneInfo("America/Los_Angeles")
# Search Console przechowuje 16 miesięcy danych.
HISTORY_DAYS = 486
# Dane pojawiają się po 2-3 dniach, czasem później, więc ostatnie dni są pobierane przy każdej synchronizacji.
RECENT_DAYS = 10
DAY = timedelta(days=1)


def google_today() -> date:
    """Zwraca dzisiejszą datę według Google."""
    return datetime.now(GOOGLE_TIME_ZONE).date()


def history_start() -> date:
    """Zwraca najstarszy dzień, który warto pobrać."""
    return google_today() - timedelta(days=HISTORY_DAYS)


def recent_start() -> date:
    """Zwraca pierwszy z ostatnich dni pobieranych przy każdej synchronizacji."""
    return google_today() - timedelta(days=RECENT_DAYS)
