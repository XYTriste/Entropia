"""管理版本链、修改与撤销。正式表、活动指针、工作量和审计使用同一事务。"""

from copy import deepcopy
from dataclasses import dataclass, replace
from datetime import datetime
from typing import Callable
from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import AuditLog, ExamPeriod, ScheduleVersion
from app.models.base import CN_TZ
from app.models.schedule_version import ScheduleVersionStatus as Status
from app.services.current_schedule import check_current, replace_current
from app.services.data_guard import lock_schedule_inputs
from app.services.draft_review import draft_review
from app.services.publication_guard import read_snapshot, publication_block_reason
from app.services.schedule_inputs import canonical, fingerprint, read_inputs
from app.services.version_snapshot import recheck


@dataclass
class VersionState:
    revision: int
    active_id: int | None
    period_id: int | None
    blocked: str | None = None
    can_undo: bool = False


async def version_state(db: AsyncSession, *, verify_projection=False) -> VersionState:
    periods = (
        await db.execute(select(ExamPeriod.id, ExamPeriod.revision, ExamPeriod.active_version_id))
    ).all()
    current = [p for p in periods if p.active_version_id is not None]
    revision = max((p.revision for p in periods), default=0)
    active = current[0] if current else None
    state = VersionState(
        revision, active.active_version_id if active else None, active.id if active else None
    )
    published = (
        await db.execute(
            select(ScheduleVersion.id, ScheduleVersion.period_id).where(
                ScheduleVersion.status == Status.PUBLISHED
            )
        )
    ).all()
    if (
        len(current) > 1
        or (active and active.revision != revision)
        or (not active and revision)
        or published != ([(state.active_id, state.period_id)] if active else [])
    ):
        state.blocked = "现行版本与批次指针不一致，旧考表须先核对"
    elif verify_projection:
        try:
            snap = {}
            if active:
                version = await get_version(db, state.active_id)
                snap = read_snapshot(version.data_snapshot)
                if (
                    not _managed(version, snap)
                    or draft_review(snap)["validation_status"] != "passed"
                ):
                    raise HTTPException(409, "现行版本缺少有效的完整快照")
            await check_current(db, snap)
            if active:
                last = await _last_switch(db)
                state.can_undo = bool(
                    last
                    and last.entity_id == state.active_id
                    and last.action.startswith("adjust:")
                    and last.action == version.kind
                )
        except HTTPException as exc:
            state.blocked = exc.detail
        except (KeyError, TypeError, AttributeError, ValueError):
            state.blocked = "现行版本明细损坏，禁止覆盖"
    return state


async def get_version(db, version_id, *, lock=False):
    v = await db.get(ScheduleVersion, version_id, populate_existing=True, with_for_update=lock)
    if not v:
        raise HTTPException(404, f"排考版本(id={version_id})不存在")
    return v


def _managed(v, snapshot):
    return bool(
        snapshot
        and snapshot.get("format") == 4
        and v.inputs_snapshot
        and v.period_id
        and snapshot.get("period_id") == v.period_id
        and snapshot.get("base_revision") == v.base_revision
        and snapshot.get("parent_version_id") == v.parent_version_id
        and snapshot.get("kind") == v.kind
        and snapshot.get("inputs_checksum") == fingerprint(read_snapshot(v.inputs_snapshot))
    )


def version_data(v, state, *, include_snapshot=False, include_report=False):
    snapshot = read_snapshot(v.data_snapshot)
    review = draft_review(snapshot, include_report=include_report or include_snapshot)
    reason = state.blocked
    if not _managed(v, snapshot):
        reason = "旧版本或缺少可复核的批次与输入，只能查看"
    elif review["validation_status"] != "passed":
        reason = "未通过硬约束校验或快照内容发生变化"
    elif v.kind == "partial":
        reason = "局部排考只能保存为预览"
    elif v.status == Status.DRAFT and v.base_revision != state.revision:
        reason = "草稿依赖的现行版本已变化，请重新生成"
    elif v.id == state.active_id:
        reason = reason or "当前已生效"
    data = {
        "id": v.id,
        "version_no": v.version_no,
        "status": v.status.value,
        "description": v.description,
        "created_at": (
            (v.created_at if v.created_at.tzinfo else v.created_at.replace(tzinfo=CN_TZ))
            .astimezone(CN_TZ)
            .isoformat()
            if v.created_at
            else None
        ),
        "success": snapshot.get("success") if snapshot else None,
        **review,
        "period_id": v.period_id,
        "parent_version_id": v.parent_version_id,
        "operator": v.operator,
        "reason": v.reason,
        "kind": v.kind,
        "base_revision": v.base_revision,
        "revision": state.revision,
        "active": v.id == state.active_id,
        "block_reason": reason,
        "adjustable": v.id == state.active_id and not state.blocked,
        "undoable": v.id == state.active_id and state.can_undo and not state.blocked,
        "publishable": not reason and v.status == Status.DRAFT and v.kind in ("full", "derived"),
        "rollbackable": not reason and v.status == Status.ARCHIVED,
    }
    if include_snapshot:
        data["snapshot"] = snapshot
    return data


async def reviewed_detail(
    db, version, state, *, include_snapshot=False, include_report=True, inputs_by_period=None
):
    """实际操作前提供最新的可用性提示。提交时仍在写锁内再次验证。"""
    data = version_data(
        version, state, include_snapshot=include_snapshot, include_report=include_report
    )
    if data["publishable"] or data["rollbackable"] or data["adjustable"]:
        try:
            await verify_version(
                db, version, check_config=data["publishable"], inputs_by_period=inputs_by_period
            )
        except HTTPException as exc:
            data.update(
                publishable=False,
                rollbackable=False,
                adjustable=False,
                undoable=False,
                block_reason=exc.detail,
            )
    return data


async def verify_version(db, v, *, inputs_by_period=None, check_config=True):
    """锁内逐项核对基础资料、批次、有效参数和所有实际场次。"""
    snapshot = read_snapshot(v.data_snapshot)
    if not _managed(v, snapshot) or draft_review(snapshot)["validation_status"] != "passed":
        raise HTTPException(409, "快照或校验记录不完整，无法复核版本")
    frozen = read_snapshot(v.inputs_snapshot)
    try:
        # 列表、详情和提交采用相同的判断。列表在本次请求内每个批次只读一次资料。
        if inputs_by_period is not None and v.period_id in inputs_by_period:
            inputs = inputs_by_period[v.period_id]
        else:
            inputs = await read_inputs(db, v.period_id)
            if inputs_by_period is not None:
                inputs_by_period[v.period_id] = inputs
        if not check_config:
            # 归档与现行版本沿用发布时的规则，不改动同批次草稿的复核输入。
            inputs = replace(inputs, config=frozen["config"])
        fresh = inputs.freeze(frozen["overrides"])
        if canonical(frozen) != canonical(fresh):
            raise HTTPException(409, "基础资料、日历或排考配置已变化，请重新排考")
        exams, _ = recheck(inputs, frozen, snapshot)
    except (ValueError, TypeError, KeyError) as exc:
        raise HTTPException(409, "版本对应的排考输入已失效") from exc
    return inputs, frozen, snapshot, exams


def build_version(db, snapshot, frozen, *, description, reason):
    now = datetime.now(CN_TZ)
    return ScheduleVersion(
        version_no=now.strftime("%Y%m%d-%H%M%S-") + uuid4().hex[:10],
        status=Status.DRAFT,
        description=description,
        created_at=now,
        period_id=snapshot["period_id"],
        parent_version_id=snapshot["parent_version_id"],
        base_revision=snapshot["base_revision"],
        kind=snapshot["kind"],
        operator=db.info["operator"],
        reason=reason,
        data_snapshot=canonical(snapshot),
        inputs_snapshot=canonical(frozen),
    )


def _check_locks(old, new, *, change_lock=False):
    by_id = {e["exam_id"]: e for e in new["exams"]}
    for row in old["exams"]:
        if not row["is_locked"] and not change_lock:
            continue
        other = by_id.get(row["exam_id"])
        if not other or (
            row != {**other, "is_locked": row["is_locked"]} if change_lock else row != other
        ):
            raise HTTPException(409, "锁定场次、考场及其监考必须保持不变")


async def _locked_state(db):
    await lock_schedule_inputs(db, exclusive=True)
    state = await version_state(db, verify_projection=True)
    if state.blocked:
        raise HTTPException(409, state.blocked)
    return state


def _require_revision(state, expected_revision):
    if expected_revision is None:
        raise HTTPException(409, "发布前复核需要提交当前修订号 expected_revision 和操作原因")
    if state.revision != expected_revision:
        raise HTTPException(409, "现行修订号已改变，请刷新后重新核对")


def _response(version, revision, *, replayed=False):
    return {
        "version_id": version.id,
        "revision": revision,
        "period_id": version.period_id,
        "parent_version_id": version.parent_version_id,
        "operation_id": version.id,
        "replayed": replayed,
    }


async def _activate(db, state, target, snapshot, *, action, reason):
    """事务由 get_db 提交。任何写入异常都交给请求事务回滚。"""
    if state.active_id:
        previous = await get_version(db, state.active_id, lock=True)
        previous.status = Status.ARCHIVED
        if previous.period_id != target.period_id:
            old_period = await db.get(ExamPeriod, previous.period_id, populate_existing=True)
            old_period.active_version_id = None
    period = await db.get(
        ExamPeriod, target.period_id, populate_existing=True, with_for_update=True
    )
    period.active_version_id = target.id
    period.revision = state.revision + 1
    target.status = Status.PUBLISHED
    await db.flush()
    await replace_current(db, snapshot)
    db.add(
        AuditLog(
            created_at=datetime.now(CN_TZ),
            action=action,
            entity_type="schedule_version",
            entity_id=target.id,
            operator=db.info["operator"],
            reason=reason,
            old_value=canonical(
                {
                    "version_id": state.active_id,
                    "revision": state.revision,
                    "period_id": state.period_id,
                }
            ),
            new_value=canonical(
                {"version_id": target.id, "revision": period.revision, "period_id": period.id}
            ),
        )
    )
    await db.flush()
    return _response(target, period.revision)


async def _last_switch(db):
    return await db.scalar(
        select(AuditLog)
        .where(AuditLog.entity_type == "schedule_version")
        .order_by(AuditLog.id.desc())
        .limit(1)
    )


async def switch_version(db, version_id, *, rollback, expected_revision, reason):
    await lock_schedule_inputs(db, exclusive=True)
    v = await get_version(db, version_id, lock=True)
    snap = read_snapshot(v.data_snapshot)
    if not _managed(v, snap):
        if rollback:
            raise HTTPException(409, "旧快照回滚已停用，缺少批次和可复核输入")
        if v.status != Status.DRAFT:
            raise HTTPException(409, "已发布或归档的版本不能重新应用")
        message = await publication_block_reason(db, v.data_snapshot)
        raise HTTPException(409, f"旧快照或内容已变化，禁止发布。{message}")
    state = await version_state(db, verify_projection=True)
    if state.blocked:
        raise HTTPException(409, state.blocked)
    action = "rollback" if rollback else "publish"
    if v.id == state.active_id:
        last = await _last_switch(db)
        if (
            last
            and last.entity_id == v.id
            and last.action == action
            and expected_revision == state.revision - 1
            and last.operator == db.info["operator"]
            and last.reason == reason
        ):
            return _response(v, state.revision, replayed=True)
        raise HTTPException(409, "该版本已生效，请刷新后核对")
    info = version_data(v, state)
    if info["validation_status"] == "unverified":
        detail = await publication_block_reason(db, v.data_snapshot)
        raise HTTPException(409, f"快照内容已变化，禁止切换。{detail}")
    if not info["rollbackable" if rollback else "publishable"]:
        raise HTTPException(409, info["block_reason"] or "该版本状态不支持此操作")
    _require_revision(state, expected_revision)
    if not rollback and v.parent_version_id != state.active_id:
        raise HTTPException(409, "草稿基线已改变")
    _, _, snapshot, _ = await verify_version(db, v, check_config=not rollback)
    if state.active_id and not rollback and state.period_id == v.period_id:
        active = await get_version(db, state.active_id)
        _check_locks(read_snapshot(active.data_snapshot), snapshot)
    return await _activate(db, state, v, snapshot, action=action, reason=reason)


def _changes(before, after):
    """仅记录发生变化的考试与岗位编号，完整前后明细可通过父版本追溯。"""

    def assignments(snapshot):
        return {
            e["exam_id"]: {
                "time_slot_id": e["time_slot_id"],
                "is_locked": e["is_locked"],
                "rooms": [r["classroom_id"] for r in e["classrooms"]],
                "teachers": [
                    [t["teacher_id"], t["role"], t.get("classroom_id")] for t in e["teachers"]
                ],
            }
            for e in snapshot["exams"]
        }

    old, new = assignments(before), assignments(after)
    if old.keys() != new.keys():
        raise HTTPException(409, "手动调整不能新增或移除考试")
    return [
        {"exam_id": eid, "before": old[eid], "after": new[eid]}
        for eid in old
        if old[eid] != new[eid]
    ]


async def revise_current(
    db: AsyncSession,
    *,
    expected_revision: int,
    reason: str,
    kind: str,
    mutate: Callable[[dict], None],
):
    state = await _locked_state(db)
    _require_revision(state, expected_revision)
    if not state.active_id:
        raise HTTPException(409, "没有生效版本")
    active = await get_version(db, state.active_id, lock=True)
    inputs, frozen, old, _ = await verify_version(db, active, check_config=False)
    updated = deepcopy(old)
    mutate(updated)
    updated.update(
        parent_version_id=active.id,
        base_revision=state.revision,
        kind=kind,
        solve_time=0,
        changes=_changes(old, updated),
    )
    recheck(inputs, frozen, updated, editing=True)
    _check_locks(old, updated, change_lock=kind == "adjust:lock")
    if not updated["changes"]:
        raise HTTPException(409, "本次调整没有改变安排")
    version = build_version(db, updated, frozen, description="人工调整", reason=reason)
    db.add(version)
    await db.flush()
    return await _activate(db, state, version, updated, action=kind, reason=reason)


async def undo_current(
    db: AsyncSession,
    *,
    expected_revision: int,
    operation_id: int | None = None,
    reason: str = "撤销最近调整",
):
    state = await _locked_state(db)
    _require_revision(state, expected_revision)
    last = await _last_switch(db)
    if (
        not last
        or not last.action.startswith("adjust:")
        or last.entity_id != state.active_id
        or (operation_id is not None and operation_id != state.active_id)
    ):
        raise HTTPException(409, "只能撤销当前版本最近一次未被覆盖的调整")
    active = await get_version(db, state.active_id, lock=True)
    if not active.parent_version_id or active.kind != last.action:
        raise HTTPException(409, "无法确认调整记录的来源")
    parent = await get_version(db, active.parent_version_id, lock=True)
    if parent.period_id != active.period_id or parent.status != Status.ARCHIVED:
        raise HTTPException(409, "无法恢复调整前的版本")
    inputs, frozen, original, _ = await verify_version(db, parent, check_config=False)
    restored = deepcopy(original)
    restored.update(
        kind="undo",
        parent_version_id=active.id,
        base_revision=state.revision,
        restored_version_id=parent.id,
        solve_time=0,
        changes=_changes(read_snapshot(active.data_snapshot), original),
    )
    recheck(inputs, frozen, restored, editing=True)
    version = build_version(db, restored, frozen, description="撤销最近调整", reason=reason)
    db.add(version)
    await db.flush()
    return await _activate(db, state, version, restored, action="undo", reason=reason)
