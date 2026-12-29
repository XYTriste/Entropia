import type { ScheduleVersion } from './results';
import { changeRequest } from './versionPolicy';

interface Post {
  teacher_id: number;
  teacher_name: string;
  role: 'fixed' | 'patrol';
}
interface Room {
  classroom_id: number;
  classroom_name: string;
}
export interface ManagedExam {
  exam_id: number;
  exam_label: string | null;
  course_name: string;
  is_locked: boolean;
  time_slot_id: number;
  exam_date: string;
  slot_code: string;
  classrooms: Room[];
  teachers: Post[];
}

interface Allocation {
  time_slot_id: number;
  is_locked: boolean;
  rooms: number[];
  teachers: [number, string, number | null][];
}
export interface RecordedChange { exam_id: number; before: Allocation; after: Allocation }

export function changeSummary(rows?: RecordedChange[]) {
  const id = (n: number) => Number.isSafeInteger(n) ? '#' + n : '未知';
  const fields = (row: Allocation) => ({
    时段: id(row.time_slot_id),
    锁定: row.is_locked ? '是' : '否',
    考场: Array.isArray(row.rooms) ? row.rooms.map(id).join('、') : '未知',
    监考: Array.isArray(row.teachers) ? row.teachers.filter(Array.isArray).map(([t, role, room]) =>
      id(t) + (role === 'patrol' ? ' 巡考' : ' 固定岗 ' + (room ? id(room) : ''))).join('、') : '未知',
  });
  if (!Array.isArray(rows)) return [];
  return rows.filter(r => r?.before && r?.after).map(row => {
    const before = fields(row.before);
    const after = fields(row.after);
    const differences = (Object.keys(before) as (keyof typeof before)[])
      .filter(field => before[field] !== after[field])
      .map(field => field + ' ' + before[field] + ' → ' + after[field]);
    return '考试 ' + id(row.exam_id) + ' · ' + (differences.join('，') || '请核对父版本明细');
  });
}

// 调整接口使用当前版本快照中的场次编号，不能拿明细表行号代替。
export function readManagedExams(rows?: ManagedExam[]): ManagedExam[] {
  if (!Array.isArray(rows)) return [];
  return rows.filter(row => row && Array.isArray(row.classrooms) && Array.isArray(row.teachers)).map(row => ({
    exam_id: row.exam_id, exam_label: row.exam_label, course_name: row.course_name,
    is_locked: row.is_locked, time_slot_id: row.time_slot_id, exam_date: row.exam_date, slot_code: row.slot_code,
    classrooms: row.classrooms.map(({ classroom_id, classroom_name }) => ({ classroom_id, classroom_name })),
    teachers: row.teachers.map(({ teacher_id, teacher_name, role }) => ({ teacher_id, teacher_name, role })),
  }));
}

export const actions = {
  lock: '锁定或解锁场次', move: '更改考试时段', room: '更换考场',
  patrol: '重排半天巡考', transfer: '转交监考', swap: '互换监考',
  batch: '转交该教师全部监考', undo: '撤销最近调整',
};

export type Action = keyof typeof actions;
export interface Choice {
  action: Action;
  examId?: number;
  sourceId?: number;
  otherExamId?: number;
  targetId?: number;
}

export function mayEdit(version: ScheduleVersion, admin: boolean, revision?: number, officialId?: number | null) {
  return admin && version.active === true && version.id === officialId && !!version.period_id &&
    version.status === 'published' && version.validation_status === 'passed' &&
    Number.isSafeInteger(revision) && version.revision === revision &&
    (version.adjustable === true || version.undoable === true);
}

export function adjustment(version: ScheduleVersion, exams: ManagedExam[], choice: Choice, reason: string) {
  const proof = changeRequest(version.revision, reason);
  if (!proof || !version.active) return null;
  const { action, examId, sourceId, otherExamId, targetId } = choice;
  if (action === 'undo') return version.undoable === true
    ? { path: '/adjustments/undo-last', body: { ...proof, operation_id: version.id } } : null;
  const exam = exams.find(e => e.exam_id === examId);
  if (version.adjustable !== true || !exam || (exam.is_locked && action !== 'lock')) return null;
  const base = { ...proof, exam_id: exam.exam_id };
  if (action === 'lock') return { path: '/adjustments/set-lock', body: { ...base, is_locked: !exam.is_locked } };
  if (action === 'patrol') return { path: '/adjustments/redo-patrol', body: { ...proof, time_slot_id: exam.time_slot_id } };
  if (!targetId) return null;
  if (action === 'move') return targetId === exam.time_slot_id ? null :
    { path: '/adjustments/move-exam-time', body: { ...base, new_time_slot_id: targetId } };
  if (!sourceId || targetId === sourceId) return null;
  if (action === 'room') return exam.classrooms.some(room => room.classroom_id === sourceId)
    ? { path: '/adjustments/change-classroom', body: { ...base, old_classroom_id: sourceId, new_classroom_id: targetId } }
    : null;
  const source = exam.teachers.find(t => t.teacher_id === sourceId);
  if (!source) return null;
  if (action === 'swap') {
    const other = exams.find(e => e.exam_id === otherExamId && !e.is_locked && e.exam_id !== examId);
    return other?.teachers.some(t => t.teacher_id === targetId)
      ? { path: '/transfer/swap', body: { ...proof, exam_a_id: exam.exam_id, teacher_a_id: sourceId,
          exam_b_id: other.exam_id, teacher_b_id: targetId } }
      : null;
  }
  const pair = { from_teacher_id: sourceId, to_teacher_id: targetId };
  if (action === 'batch') return { path: '/transfer/batch', body: { ...proof, ...pair } };
  return { path: '/transfer/transfer', body: { ...base, ...pair, role: source.role } };
}
