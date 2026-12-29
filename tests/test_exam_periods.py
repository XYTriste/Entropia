"""批次日历只增不覆盖，默认查询不能混入其他批次。"""

from datetime import date

import pytest
from fastapi import HTTPException
from sqlalchemy import select

from app.models import AuditLog, ExamPeriod, ScheduleVersion, TimeSlot
from app.models.schedule_version import ScheduleVersionStatus
from app.services.exam_periods import resolve_period
from tests.factories import ScheduleVersionFactory, TimeSlotFactory

SLOTS = "/api/time-slots/"
GENERATE = SLOTS + "generate"
JUNE = {"start_date": "2026-06-01", "weeks": 2}
JULY = {"start_date": "2026-07-06", "weeks": 1}


def data(response):
    assert response.status_code == 200, response.text
    return response.json()["data"]


async def state(db):
    """直接对比事务前后各表数据，包含批次指针、版本与审计记录。"""
    return [
        (await db.execute(select(model.__table__).order_by(model.id))).all()
        for model in (ExamPeriod, TimeSlot, ScheduleVersion, AuditLog)
    ]


async def test_only_admin_can_explicitly_add_another_period(
    client, db_session, sample_time_slots, access_codes
):
    first = data(await client.post(GENERATE, auth=access_codes["operator"], json=JUNE))
    assert first["total"] == 40
    assert {s["period_id"] for s in first["items"]} == {first["period_id"]}
    before = await state(db_session)
    assert (await client.post(GENERATE, json=JULY)).status_code == 409
    extra = {**JULY, "new_period": True}
    response = await client.post(
        GENERATE, auth=access_codes["operator"], headers={"X-Operator": "admin"}, json=extra
    )
    assert response.status_code == 403
    assert await state(db_session) == before

    second = data(await client.post(GENERATE, json=extra))
    assert second["total"] == 20
    assert first["period_id"] != second["period_id"]
    assert {s["period_id"] for s in second["items"]} == {second["period_id"]}
    assert data(await client.post(GENERATE, json=JUNE)) == first
    assert data(await client.post(GENERATE, json=extra)) == second
    assert data(await client.get(SLOTS + "periods"))["total"] == 2


@pytest.mark.parametrize(
    "payload",
    [
        {"start_date": "2026-05-25", "weeks": 2},
        {"start_date": "2026-06-01", "weeks": 1},
        {"start_date": "2026-06-08", "weeks": 2},
    ],
)
async def test_overlap_rejected_in_both_directions(client, db_session, sample_time_slots, payload):
    data(await client.post(GENERATE, json=JUNE))
    before = await state(db_session)
    response = await client.post(GENERATE, json={**payload, "new_period": True})
    assert response.status_code == 409
    assert await state(db_session) == before


async def test_default_and_explicit_periods_filter_slots_and_matrix(
    client, db_session, sample_time_slots, access_codes
):
    assert await resolve_period(db_session) is None
    assert data(await client.get(SLOTS + "periods")) == {"total": 0, "items": []}
    july = data(await client.post(GENERATE, json=JULY))["period_id"]
    june = data(await client.post(GENERATE, json={**JUNE, "new_period": True}))["period_id"]
    assert (await resolve_period(db_session)).id == june
    assert data(await client.get(SLOTS))["period_id"] == june

    published = ScheduleVersionFactory(period_id=july, status=ScheduleVersionStatus.PUBLISHED)
    db_session.add(published)
    await db_session.flush()
    active = await resolve_period(db_session, july)
    active.active_version_id = published.id
    active.revision = 1
    await db_session.commit()
    assert (await resolve_period(db_session)).id == july
    assert (await resolve_period(db_session, june)).id == june
    periods = data(await client.get(SLOTS + "periods", auth=access_codes["viewer"]))
    assert periods["items"] == [
        {"id": june, **JUNE, "revision": 0, "active_version_id": None},
        {"id": july, **JULY, "revision": 1, "active_version_id": published.id},
    ]
    for query, expected_id, weeks, first_day in (
        ({}, july, 1, JULY["start_date"]),
        ({"period_id": june}, june, 2, JUNE["start_date"]),
    ):
        result = data(await client.get(SLOTS, params=query))
        assert result["period_id"] == expected_id
        assert len([s for s in result["items"] if s["period_id"] is None]) == 20
        dated = [s for s in result["items"] if s["exam_date"]]
        assert len(dated) == 20 * weeks
        assert {s["period_id"] for s in dated} == {expected_id}
        monday = data(await client.get(SLOTS, params={**query, "day_of_week": 1}))
        assert monday["total"] == (weeks + 1) * 4
        overview = data(await client.get(SLOTS + "overview", params=query))
        assert overview["period_id"] == expected_id
        assert min(overview["matrix"]) == first_day and len(overview["matrix"]) == weeks * 5

    # 已发布的批次不妨碍管理员另建不相交批次，原有日历和版本指针不变。
    before = await state(db_session)
    adjacent = {"start_date": "2026-06-15", "weeks": 1, "new_period": True}
    assert data(await client.post(GENERATE, json=adjacent))["total"] == 20
    after = await state(db_session)
    assert after[0][: len(before[0])] == before[0] and after[1][: len(before[1])] == before[1]
    assert after[2] == before[2]
    assert (await resolve_period(db_session)).id == july


async def test_unknown_period_never_falls_back(client, db_session, sample_time_slots):
    data(await client.post(GENERATE, json=JUNE))
    with pytest.raises(HTTPException) as exc:
        await resolve_period(db_session, 999)
    assert exc.value.status_code == 404
    for path in (SLOTS, SLOTS + "overview"):
        assert (await client.get(path, params={"period_id": 999})).status_code == 404


@pytest.mark.parametrize("legacy", [True, False])
async def test_dated_slots_cannot_be_deleted_even_without_exams(
    client, db_session, sample_time_slots, legacy
):
    if legacy:
        slot = TimeSlotFactory(exam_date=date(2026, 6, 1), day_of_week=1, slot_code="T1")
        db_session.add(slot)
        await db_session.commit()
        sid = slot.id
        listing = data(await client.get(SLOTS))
        assert listing["period_id"] is None and listing["total"] == 21
    else:
        sid = data(await client.post(GENERATE, json=JUNE))["items"][0]["id"]
    before = await state(db_session)
    assert (await client.delete(f"{SLOTS}{sid}")).status_code == 409
    batch = await client.post("/api/import-export/batch-delete/time-slots", json={"ids": [sid]})
    assert batch.status_code == 409
    if legacy:
        response = await client.post(GENERATE, json={**JUNE, "new_period": True})
        assert response.status_code == 409
    assert await state(db_session) == before


async def test_reuse_does_not_overwrite_a_modified_calendar(client, db_session, sample_time_slots):
    sid = data(await client.post(GENERATE, json=JUNE))["items"][0]["id"]
    slot = await db_session.get(TimeSlot, sid)
    slot.start_time = "09:00"
    await db_session.commit()
    before = await state(db_session)
    for new_period in (True, False):
        response = await client.post(GENERATE, json={**JUNE, "new_period": new_period})
        assert response.status_code == 409
    assert await state(db_session) == before
