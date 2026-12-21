from datetime import datetime, timedelta

import pytest
from django.utils import timezone

from apps.tracking.models import BotVisit, Conversion, PageView, Project

NOW = timezone.make_aware(datetime(2026, 12, 20, 12, 0))
SITE = "https://sklep.example.pl"


@pytest.fixture
def project(db):
    return Project.objects.create(name="Sklep")


@pytest.fixture
def other_project(db):
    return Project.objects.create(name="Inny")


def _received(model, record, days_ago, minutes):
    """Nadpisuje `received_at` (auto_now_add) względem NOW."""
    at = NOW - timedelta(days=days_ago) + timedelta(minutes=minutes)
    model.objects.filter(pk=record.pk).update(received_at=at)


@pytest.fixture
def make_pageview(project):
    """Fabryka odsłon w projekcie `project` (lub innym), z czasem względem NOW."""

    def make(session, path="/", *, days_ago=1, minutes=0, kind="direct", host="", title="Strona", **fields):
        fields.setdefault("project", project)
        fields.setdefault("event", PageView.Event.PAGEVIEW)
        record = PageView.objects.create(
            origin=SITE,
            url=SITE + path,
            session_id=session,
            visitor_id=f"v-{session}",
            title=title,
            source_kind=kind,
            source_host=host,
            **fields,
        )
        _received(PageView, record, days_ago, minutes)
        return record

    return make


@pytest.fixture
def make_conversion(project):
    """Fabryka konwersji w projekcie `project`, 30 minut po odsłonie z tego samego dnia."""

    def make(session, kind, *, amount=None, currency="", days_ago=1):
        record = Conversion.objects.create(
            project=project,
            origin=SITE,
            url=SITE + "/koszyk",
            session_id=session,
            event_type=kind,
            amount=amount,
            currency=currency,
        )
        _received(Conversion, record, days_ago, 30)
        return record

    return make


@pytest.fixture
def make_bot_visit(project):
    """Fabryka wizyt botów AI w projekcie `project` (lub innym), z czasem względem NOW."""

    def make(name, operator, purpose, path="/", *, status=200, days_ago=1, **fields):
        fields.setdefault("project", project)
        record = BotVisit.objects.create(
            origin=SITE,
            url=SITE + path,
            session_id="bot",
            user_agent=name,
            bot_name=name,
            operator=operator,
            purpose=purpose,
            status_code=status,
            **fields,
        )
        _received(BotVisit, record, days_ago, 0)
        return record

    return make
