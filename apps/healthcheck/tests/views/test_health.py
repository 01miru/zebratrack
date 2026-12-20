from django.urls import reverse


def test_health(client):
    response = client.get(reverse("healthcheck:health"))
    assert response.status_code == 200
    assert response.json() == {"service": "ZebraTrack", "status": "ok"}
