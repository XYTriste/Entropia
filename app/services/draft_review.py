"""生成时的校验记录。只用于解释草稿，不能作为发布凭证。"""

import hashlib
import json

from app.engine.validation import ValidationReport


def _digest(snapshot: dict) -> str:
    # 防止明细被单独编辑后仍展示旧结论。校验和仅用于发现内容变化。
    payload = {k: v for k, v in snapshot.items() if k != "validation_checksum"}
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(encoded.encode()).hexdigest()


def record_review(snapshot: dict, report: ValidationReport, **context) -> None:
    validation = report.as_dict()
    for issue in validation["issues"]:
        if issue["objects"].pop("student_id", None) is not None:
            issue["message"] = "同一学生重复计入课程或在同一时段参加多场考试"
    snapshot["validation"] = validation
    snapshot["violations"] = [issue["message"] for issue in validation["issues"]]
    snapshot["validation_context"] = {"schema": 1, **context}
    snapshot["validation_checksum"] = _digest(snapshot)


def draft_review(snapshot: dict | None, *, include_report: bool = True) -> dict:
    """历史版本、明细已改变或报告不一致时保守退回未校验。"""
    status = "unverified"
    snapshot = snapshot or {}
    context = snapshot.get("validation_context")
    report = snapshot.get("validation")
    if (
        isinstance(context, dict)
        and context.get("schema") == 1
        and isinstance(report, dict)
        and isinstance(report.get("issues"), list)
        and isinstance(report.get("valid"), bool)
        and report["valid"] is snapshot.get("success")
        and report["valid"] == (not report["issues"])
        and snapshot.get("validation_checksum") == _digest(snapshot)
    ):
        status = "passed" if report["valid"] else "failed"
    data = {"validation_status": status, "publishable": False}
    if include_report:
        data["validation"] = report if status != "unverified" else None
    return data
