"""从实际 ASGI 入口覆盖匿名、权限、审计与现行表只读保护。"""

import logging
import re

import pytest
from fastapi.routing import APIRoute
from sqlalchemy import func, select

from app.config import get_settings
from app.main import app
from app.models import AuditLog, Exam, ExamTeacher, Major, PatrolTeacher, Teacher
from app.models.schedule_version import ScheduleVersionStatus
from scripts.create_account import issue_account


async def test_all_business_routes_challenge_anonymous_clients(client):
    checked = set()
    for route in app.routes:
        if not isinstance(route, APIRoute) or not route.path.startswith("/api/"):
            continue
        if route.path == "/api/health":
            continue
        for method in route.methods:
            url = re.sub(r"\{[^}]+\}", "1", route.path)
            response = await client.request(method, url, auth=None, follow_redirects=False)
            assert response.status_code == 401, (method, route.path, response.status_code)
            assert response.headers["www-authenticate"].startswith("Basic")
            assert "no-store" in response.headers["cache-control"]
            checked.add((method, route.path))
    assert ("GET", "/api/session") in checked
    assert ("POST", "/api/scheduler/apply/{version_id}") in checked
    assert len(checked) >= 80


async def test_unconfigured_server_refuses_business_api(client, monkeypatch):
    monkeypatch.setattr(get_settings(), "ACCOUNTS", {})
    assert (await client.get("/api/health", auth=None)).status_code == 200
    assert (await client.get("/api/teachers/")).status_code == 503
    assert (await client.post("/api/majors/", json={"name": "测试"})).status_code == 503


async def test_invalid_credential_and_forged_role_do_not_authorize(client, access_codes):
    name, token = access_codes["admin"]
    for auth in ((name, "wrong"), ("other", token), (name, "")):
        assert (await client.get("/api/session", auth=auth)).status_code == 401
    response = await client.get(
        "/api/session", auth=access_codes["viewer"], headers={"X-Role": "admin"}
    )
    assert response.json() == {"name": "test-viewer", "role": "viewer"}
    assert token not in repr(get_settings())
    assert token not in response.text


@pytest.mark.parametrize("role", ["viewer", "operator", "exporter"])
async def test_non_admin_cannot_clear_publish_delete_or_read_audit(
    client, access_codes, role, db_session, sample_majors
):
    await db_session.commit()
    for method, path in (
        ("POST", "/api/import-export/clear-data"),
        ("POST", "/api/import-export/batch-delete/majors"),
        ("POST", "/api/import-export/init-time-slots"),
        ("POST", "/api/scheduler/apply/1"),
        ("POST", "/api/scheduler/rollback/1"),
        ("POST", "/api/adjustments/move-exam-time"),
        ("POST", "/api/transfer/batch"),
        ("DELETE", "/api/scheduler/versions/1"),
        ("DELETE", "/api/majors/1"),
        ("GET", "/api/audit-logs/"),
        ("GET", "/api/chat/status"),
    ):
        response = await client.request(
            method, path, auth=access_codes[role], json={"confirm": True}
        )
        assert response.status_code == 403, (method, path)
    assert await db_session.scalar(select(func.count()).select_from(Major)) == len(sample_majors)
    assert not await db_session.scalar(select(func.count()).select_from(AuditLog))


@pytest.mark.parametrize("status", [ScheduleVersionStatus.DRAFT, ScheduleVersionStatus.ARCHIVED])
async def test_unreliable_version_exports_are_refused(
    client, db_session, sample_schedule_version, status, access_codes
):
    sample_schedule_version.status = status
    version_id = sample_schedule_version.id
    await db_session.commit()
    for kind in ("excel", "json", "teacher-stats", "sql"):
        response = await client.get(
            f"/api/import-export/export/{kind}",
            params={"version_id": version_id},
            auth=access_codes["exporter"],
        )
        assert response.status_code == 409
        assert "content-disposition" not in response.headers
    assert not await db_session.scalar(select(func.count()).select_from(AuditLog))


@pytest.mark.parametrize("role", ["viewer", "exporter"])
async def test_non_writers_cannot_edit_or_generate(client, access_codes, role):
    auth = access_codes[role]
    assert (await client.get("/api/teachers/", auth=auth)).status_code == 200
    for method, path in (
        ("POST", "/api/majors/"),
        ("PUT", "/api/teachers/1"),
        ("PATCH", "/api/teachers/1/toggle-active"),
        ("POST", "/api/import-export/import-excel-all"),
        ("POST", "/api/time-slots/generate"),
        ("POST", "/api/scheduler/run"),
    ):
        response = await client.request(method, path, auth=auth)
        assert response.status_code == 403, (method, path)


async def test_authorized_write_and_export_record_real_operator(
    client, db_session, access_codes, caplog
):
    caplog.set_level(logging.INFO, logger="uvicorn.error.access_control")
    result = await client.post(
        "/api/majors/",
        auth=access_codes["operator"],
        headers={"X-Operator": "admin"},
        json={"name": "测试新专业", "operator": "fake"},
    )
    assert result.status_code in (200, 201)
    for role in ("viewer", "operator"):
        for kind in ("excel", "teacher-stats", "json", "sql"):
            response = await client.get(
                f"/api/import-export/export/{kind}", auth=access_codes[role]
            )
            assert response.status_code == 403
    result = await client.get("/api/import-export/export/json", auth=access_codes["exporter"])
    assert result.status_code == 200
    assert "no-store" in result.headers["cache-control"]
    records = (await db_session.scalars(select(AuditLog).order_by(AuditLog.id))).all()
    assert [(r.operator, r.action) for r in records] == [
        ("test-operator", "api_write"),
        ("test-exporter", "export_data"),
    ]
    assert "operator=test-viewer" in caplog.text and "status=403" in caplog.text
    assert "测试新专业" not in caplog.text
    assert all(token not in caplog.text for _, token in access_codes.values())


async def test_cross_site_write_is_rejected(client, db_session):
    for headers in (
        {"Origin": "https://other.invalid"},
        {"Origin": "null"},
        {"Sec-Fetch-Site": "cross-site"},
    ):
        response = await client.post("/api/majors/", headers=headers, json={"name": "跨站变更"})
        assert response.status_code == 403
    assert not await db_session.scalar(select(func.count()).select_from(Major))
    assert (await client.get("/api/session", headers={"Origin": "http://test"})).status_code == 200


async def test_schedule_is_read_only_even_without_version(client, db_session, sample_exam):
    slot_id = sample_exam.time_slot_id
    db_session.add(PatrolTeacher(time_slot_id=slot_id, teacher_id=3))
    await db_session.commit()

    async def snapshot():
        return {
            table.__tablename__: (
                await db_session.execute(table.__table__.select().order_by(table.id))
            ).all()
            for table in (Exam, ExamTeacher, PatrolTeacher, Teacher, AuditLog)
        }

    before = await snapshot()
    for method, path in (
        ("POST", "/api/adjustments/redo-patrol"),
        ("POST", "/api/adjustments/move-exam-time"),
        ("POST", "/api/adjustments/undo-last"),
        ("POST", "/api/transfer/transfer"),
        ("POST", "/api/transfer/batch"),
        ("POST", "/api/transfer/swap"),
        ("PATCH", "/api/teachers/1/toggle-active"),
        ("POST", "/api/import-export/import-excel-all"),
        ("PUT", "/api/courses/1"),
    ):
        response = await client.request(
            method, path, json={"time_slot_id": slot_id, "reason": "测试"}
        )
        assert response.status_code == 409, (method, path, response.text)
        assert await snapshot() == before


async def test_kpi_never_equates_missing_validation_with_zero(client):
    response = await client.get("/api/kpi/")
    assert response.status_code == 200
    data = response.json()["data"]
    assert data["validation_status"] == "unverified"
    assert data["conflict_count"] is None


def test_account_issuance_uses_new_secret_each_time():
    first, first_entry = issue_account("scheduler-01", "operator")
    second, second_entry = issue_account("scheduler-01", "operator")
    assert first != second and first_entry != second_entry
    assert first not in first_entry["scheduler-01"].model_dump_json()


async def test_rejected_parameters_do_not_look_like_completed_operations(client, db_session):
    assert (await client.post("/api/majors/", json={})).status_code == 422
    assert (await client.get("/api/import-export/export/json?version_id=oops")).status_code == 422
    assert not await db_session.scalar(select(func.count()).select_from(AuditLog))
