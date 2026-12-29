import type { CourseCreate, CourseUpdate } from '@/api/courses';
import type { Class, Course, TimeSlot } from '@/types';

export const weekdays = ['周一', '周二', '周三', '周四', '周五'];

export function templateOptions(slots: TimeSlot[], day: number, ab: boolean) {
  const templates = slots.filter(slot =>
    !slot.examDate && slot.periodId == null && slot.dayOfWeek === day && weekdays[day - 1]
  ).sort((a, b) => a.code.localeCompare(b.code));
  if (!ab) return templates;
  return templates.filter(slot => {
    const next = slot.code === 'T1' ? 'T2' : slot.code === 'T3' ? 'T4' : null;
    return slot.isContinuous && templates.some(pair => pair.code === next && slot.endTime <= pair.startTime);
  });
}

type CourseRequest = { mode: 'create'; payload: CourseCreate } |
  { mode: 'update'; id: number; payload: CourseUpdate };

export function courseRequest(
  fields: FormData, classes: Pick<Class, 'id' | 'grade'>[], slots: TimeSlot[], existing?: Course,
): CourseRequest {
  const name = String(fields.get('name') || '').trim();
  if (!name || name.length > 100) throw new Error('请填写 1 至 100 个字符的课程名称。');
  const course_type = fields.get('course_type');
  if (course_type !== 'public' && course_type !== 'major') throw new Error('请选择课程类型。');
  const needs_ab = fields.get('needs_ab') === 'yes';
  const payload: CourseCreate = { name, course_type, needs_ab };

  if (course_type === 'public') {
    const day = Number(fields.get('day'));
    const id = fields.get('slot');
    // 带具体日期的历史安排可能不属于当前批次。保留该安排时不改原字段。
    const preserve = existing?.course_type === 'public' && id === 'unchanged' &&
      existing.dept_assigned_date === day && weekdays[day - 1] && existing.dept_assigned_time_slot_id &&
      existing.needs_ab === needs_ab;
    if (!preserve) {
      const slot = templateOptions(slots, day, needs_ab).find(s => s.id === Number(id));
      if (!slot) throw new Error('请选择与指定星期和 AB 卷要求相符的周模板时段。');
      payload.dept_assigned_date = slot.dayOfWeek;
      payload.dept_assigned_time_slot_id = slot.id;
    }
  } else if (existing?.course_type === 'public') {
    throw new Error('当前接口无法清除公共课指定时段，暂不支持将公共课改为专业课。');
  }

  if (existing) {
    if (needs_ab && !existing.needs_ab && (existing.linked_classes?.length ?? 0) < 2) {
      throw new Error('启用 AB 卷至少需要关联两个班级。');
    }
    // 编辑接口不接受 class_ids，不能通过逐条解绑再重绑来模拟一次保存。
    return { mode: 'update', id: existing.id, payload };
  }

  const selected = new Set(fields.getAll('class_ids').map(Number));
  if (!selected.size) throw new Error('请至少选择一个关联班级。');
  if (needs_ab && selected.size < 2) throw new Error('AB 卷至少需要选择两个班级。');
  const class_ids = classes.filter(c => selected.has(c.id)).map(c => ({ class_id: c.id, grade: c.grade }));
  if (class_ids.length !== selected.size) throw new Error('所选班级已变化，请重新选择。');
  return { mode: 'create', payload: { ...payload, class_ids } };
}
