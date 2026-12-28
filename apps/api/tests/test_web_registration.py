from tests._helpers import make_platform_admin, token_for
from tests.test_farmer import _h, _login, _onboard_body, _seed_locations


async def test_owner_registration_requires_review_and_is_account_scoped(client):
    await _seed_locations()
    a = _h(await _login(client, "9999911001"))
    b = _h(await _login(client, "9999911002"))
    data = {
        "name": "Sample",
        "owner_name": "Test",
        "brands": ["Sample"],
        "owner_phone": "9999911002",
    }
    url = "/v1/onboarding"
    first = await client.post(url + "/start", headers=a, json=data)
    assert first.status_code == 201, first.text
    assert (await client.post(url + "/start", headers=a, json=data)).status_code == 422
    assert (await client.get(url + "/status", headers=b)).status_code == 404
    assert (await client.post(url + "/submit", headers=b)).status_code == 404
    assert (await client.post(url + "/submit", headers=a)).status_code == 409
    assert (
        await client.post("/v1/farmer/onboard", headers=a, json=_onboard_body())
    ).status_code == 409
    hours = {"business_hours": {"mon": ["09:00", "17:00"]}}
    assert (await client.put(url + "/contact-hours", headers=a, json=hours)).is_success
    areas = {"tehsil_codes": [904101]}
    assert (await client.put(url + "/service-areas", headers=a, json=areas)).is_success
    state = (await client.get(url + "/status", headers=a)).json()
    assert state["setup_checklist"]["contact_hours"] and state["setup_checklist"]["service_areas"]
    assert (await client.post(url + "/submit", headers=a)).is_success
    assert (await _login(client, "9999911001"))["active_kind"] == "account"
    assert (await _login(client, "9999911002"))["active_kind"] == "account"
    assert (await client.post(url + "/start", headers=b, json=data)).status_code == 201
    second = (await client.get(url + "/status", headers=b)).json()
    assert second["id"] != state["id"]
    assert not second["setup_checklist"]["contact_hours"]
    invite = {"name": "Example", "phone": "9999911003", "role": "sales"}
    assert (await client.post(url + "/invite-staff", headers=a, json=[invite])).is_success
    assert (await _login(client, invite["phone"]))["active_kind"] == "account"
    admin, _ = await make_platform_admin("9999911004")
    headers = {"Authorization": "Bearer " + token_for(admin, "platform_admin", None)}
    path = "/v1/admin/onboarding/" + state["id"] + "/approve"
    assert (await client.post(path, headers=headers)).is_success
    assert (await client.post(url + "/invite-staff", headers=a, json=[invite])).status_code == 403
    assert (await _login(client, "9999911001"))["active_kind"] == "staff"
    assert (await _login(client, invite["phone"]))["active_kind"] == "staff"
    assert (await _login(client, "9999911002"))["active_kind"] == "account"
