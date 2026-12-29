import type { ValidationStatus } from './validation';

export interface VersionState {
  period_id: number | null;
  parent_version_id: number | null;
  kind: string | null;
  operator: string | null;
  reason: string | null;
  base_revision: number | null;
  revision: number;
  publishable: boolean;
  rollbackable: boolean;
  active: boolean;
  adjustable: boolean;
  undoable: boolean;
  validation_status: ValidationStatus;
  block_reason: string | null;
}

export type VersionAction = 'apply' | 'rollback';

export function versionAction(version: VersionState, isAdmin: boolean): VersionAction | null {
  if (!isAdmin || !version.period_id || version.active !== false ||
      version.block_reason || version.kind === 'partial' ||
      !Number.isSafeInteger(version.revision) || version.revision < 0 ||
      version.validation_status !== 'passed') return null;
  if (version.publishable === true && !version.rollbackable) return 'apply';
  if (version.rollbackable === true && !version.publishable) return 'rollback';
  return null;
}

export function versionKind(kind?: string | null) {
  if (kind?.startsWith('adjust:')) {
    const names: Record<string, string> = {
      lock: '锁定或解锁', move_exam_time: '更改时段', change_classroom: '变更考场',
      change_teacher: '更换监考', redo_patrol: '重排巡考', teacher_swap: '互换监考',
      teacher_transfer: '转交监考', teacher_batch_transfer: '批量调剂',
    };
    return names[kind.slice(7)] ?? '调整';
  }
  switch (kind) {
    case 'full': return '全量排考';
    case 'partial': return '局部排考';
    case 'derived': return '派生版本';
    case 'undo': return '撤销调整';
    default: return '历史版本';
  }
}

export function changeRequest(revision: number, reason: string) {
  const text = reason.trim();
  if (!Number.isSafeInteger(revision) || revision < 0 || !text || Array.from(text).length > 255) return null;
  return { expected_revision: revision, reason: text };
}

// 只有完整列表中所有启用课程都已选中，且策略为全量时，才选择服务端全量范围。
export function courseScope(courses: { id: number }[], selected: number[], full: boolean) {
  const ids = new Set(selected);
  return full && courses.length && courses.every(c => ids.has(c.id)) ? null : selected;
}
