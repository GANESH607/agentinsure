"""Mock CRM endpoint tests."""


def test_lead_can_be_created_and_updated(crm_client):
    created = crm_client.post(
        "/api/v1/leads",
        json={"full_name": "Avery Customer", "email": "avery@example.com"},
    )
    assert created.status_code == 201
    lead_id = created.json()["id"]

    updated = crm_client.patch(
        f"/api/v1/leads/{lead_id}",
        json={"status": "qualified"},
    )
    assert updated.status_code == 200
    assert updated.json()["status"] == "qualified"
    assert updated.json()["full_name"] == "Avery Customer"


def test_missing_lead_returns_not_found(crm_client):
    response = crm_client.patch("/api/v1/leads/98765", json={"status": "qualified"})
    assert response.status_code == 404
    assert response.json()["error"]["message"] == "Lead not found"


def test_interaction_and_callback_are_persisted(crm_client):
    interaction = crm_client.post(
        "/api/v1/interactions",
        json={
            "channel": "chat",
            "interaction_type": "inquiry",
            "notes": "Asked about coverage",
            "metadata": {"topic": "auto"},
        },
    )
    assert interaction.status_code == 201
    assert interaction.json()["metadata"] == {"topic": "auto"}

    callback = crm_client.post(
        "/api/v1/callbacks",
        json={"scheduled_at": "2030-01-02T10:00:00Z", "notes": "Call back"},
    )
    assert callback.status_code == 201
    assert callback.json()["status"] == "scheduled"
