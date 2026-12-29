"""从全量模板到发布、回滚的真实接口流程，核对权限、审计及四种导出。"""

from io import BytesIO

from openpyxl import load_workbook
from sqlalchemy import func, select

from app.models import AuditLog, Major, Teacher
from export_results import download_excel
from tests.io_sample import sample_workbook

IO = "/api/import-export"


async def test_template_to_archived_reports(client, db_session, sample_time_slots, access_codes):
    async def upload(invalid, preview):
        result = await client.post(
            f"{IO}/import-excel-all",
            files={"file": ("template.xlsx", sample_workbook(invalid=invalid))},
            params={"dry_run": preview},
            auth=access_codes["operator"],
        )
        assert result.status_code == 200, result.text
        return result.json()["data"]

    for preview in (True, False):
        rejected = await upload(True, preview)
        assert not rejected["committed"] and rejected["success_count"] == 0
        issue = rejected["issues"][0]
        assert issue["sheet_name"] == "学生" and issue["cell"] == "C2"
    review = await upload(False, True)
    assert review["success"] and review["valid_count"] == 12 and not review["committed"]
    for model in (AuditLog, Major, Teacher):
        assert not await db_session.scalar(select(func.count()).select_from(model))
    result = await upload(False, False)
    assert result["committed"] and result["success_count"] == review["valid_count"]
    record = (await db_session.scalars(select(AuditLog))).one()
    assert record.operator == "test-operator" and record.action == "api_write"

    period = await client.post(
        "/api/time-slots/generate", json={"start_date": "2026-06-01", "weeks": 2}
    )
    assert period.status_code == 200, period.text

    async def draft(fixed):
        job = (
            await client.post("/api/scheduler/run", json={"fixed_teachers_per_room": fixed})
        ).json()["data"]
        assert job["status"] == "completed", job
        return job["result"]["version_id"]

    async def export(version, fmt="json"):
        response = await client.get(
            f"{IO}/export/{fmt}",
            params={"version_id": version} if version else {},
            auth=access_codes["exporter"],
        )
        assert response.status_code == 200, response.text[:200]
        if fmt == "json":
            return response.json()["data"]
        assert f"_v{version}" in response.headers["content-disposition"]
        if fmt == "sql":
            assert "INSERT INTO exam_classroom_classes " in response.text
        else:
            workbook = load_workbook(BytesIO(response.content))
            sheet = workbook["教师监考场次统计表"]
            assert sheet.max_row >= 8
            assert f"版本 #{version}" in sheet.oddHeader.center.text
            assert "草稿" in workbook.properties.title or "归档" in workbook.properties.title

    async def switch(vid, revision, action="apply"):
        result = await client.post(
            f"/api/scheduler/{action}/{vid}",
            json={"expected_revision": revision, "reason": "版本报表核对"},
        )
        assert result.status_code == 200, result.text

    first = await draft(2)
    original = await export(first)
    assert original["version_id"] == first and original["version_status"] == "draft"
    assert original["total_exams"] == 1 and (await export(None))["total_exams"] == 0
    for fmt in ("excel", "teacher-stats", "sql"):
        await export(first, fmt)
    await switch(first, 0)
    second = await draft(1)
    await switch(second, 1)
    current = await export(None)
    assert current["version_id"] == second and current["version_status"] == "published"
    assert sum(t["total_slots"] for t in current["teacher_workload"]) == 3
    archived = await export(first)
    assert archived["version_status"] == "archived"
    assert sum(t["total_slots"] for t in archived["teacher_workload"]) == 4
    for fmt in ("excel", "teacher-stats", "sql"):
        await export(first, fmt)
    await switch(first, 2, "rollback")
    restored = await export(None)
    for key in ("exams", "period_id", "teacher_workload", "patrol_teachers"):
        assert original[key] == archived[key] == restored[key], key
    assert restored["version_id"] == first
    for fmt in ("json", "excel", "teacher-stats", "sql"):
        assert (await client.get(f"{IO}/export/{fmt}?version_id=9999")).status_code == 404
        assert (await client.get(f"{IO}/export/{fmt}?version_id=0")).status_code == 422
    records = (
        await db_session.scalars(
            select(AuditLog).where(AuditLog.action == "export_data", AuditLog.entity_id == first)
        )
    ).all()
    # 8 次指定版本导出，加上回滚后省略版本号的 1 次现行表导出。
    assert len(records) == 9 and all(row.operator == "test-exporter" for row in records)
    cli = await download_excel(*access_codes["exporter"], first)
    workbook = load_workbook(BytesIO(cli))
    assert len(workbook.sheetnames) == 6
    assert workbook["排考总览表"]["B2"].value == "高等数学A"
