export type ValidationStatus = 'passed' | 'failed' | 'unverified';

interface ValidationIssue {
  code: string;
  message: string;
  severity: 'error';
  objects: Record<string, unknown>;
  actual: unknown;
  required: unknown;
}

interface ValidationReport {
  valid: boolean;
  issues: ValidationIssue[];
}

export interface ValidationFields {
  validation_status: ValidationStatus;
  publishable: boolean;
  validation: ValidationReport | null;
}

export interface ReviewSource extends ValidationFields {
  violations?: unknown;
  snapshot?: { validation?: ValidationReport | null; violations?: unknown } | null;
}

export function validationLabel(status?: ValidationStatus) {
  if (status === 'passed') return '独立校验通过';
  if (status === 'failed') return '独立校验未通过';
  return '未校验';
}

// 只展示排考资源编号及日期节次，避免把名单、学号等附加字段带到界面。
function objectSummary(objects: ValidationIssue['objects']) {
  if (!objects || typeof objects !== 'object') return '';
  const parts: string[] = [];
  const labels = { course: '课程', class: '班级', classroom: '考场', teacher: '教师', exam: '考试', time_slot: '时段' };
  const addIds = (label: string, value: unknown) => {
    const values = Array.isArray(value) ? value : [value];
    const ids = values.filter(id => Number.isSafeInteger(id) || (typeof id === 'string' && /^\d+$/.test(id)));
    if (ids.length) parts.push(label + ' #' + ids.join('、#'));
  };
  for (const [key, label] of Object.entries(labels)) {
    addIds(label, objects[key + '_id'] ?? objects[key + '_ids']);
  }
  const entity = objects.entity;
  if (typeof entity === 'string' && [...Object.values(labels), '教室'].includes(entity)) {
    if (objects.id == null) parts.push(entity);
    else addIds(entity, objects.id);
  }
  const days = Array.isArray(objects.days) ? objects.days : [objects.day];
  const dates = days.filter(day => typeof day === 'string' && /^(?:\d{4}-\d{2}-\d{2}|周[1-7一二三四五六日])$/.test(day));
  if (dates.length) parts.push(dates.join('、'));
  if (typeof objects.slot_code === 'string' && /^T\d+$/.test(objects.slot_code)) parts.push(objects.slot_code);
  return parts.join(' · ');
}

function displayValue(value: unknown) {
  const scalar = (item: unknown) => {
    if (item === null) return '无';
    if (typeof item === 'boolean') return item ? '是' : '否';
    if (typeof item === 'number' || typeof item === 'string') return String(item) || '空字符串';
    return '未提供';
  };
  return Array.isArray(value) ? value.map(scalar).join('、') || '空列表' : scalar(value);
}

// 顶层字段优先。旧快照即使自称成功，也不能将未校验升级为通过。
export function readDraftReview(source: ReviewSource) {
  const report = source.validation === undefined ? source.snapshot?.validation : source.validation;
  const issues = Array.isArray(report?.issues) ? report.issues : null;
  let status: ValidationStatus = 'unverified';
  if (source.validation_status === 'failed') {
    status = 'failed';
  } else if (source.validation_status === 'passed' && report?.valid === true && issues?.length === 0) {
    status = 'passed';
  }

  const notes = source.violations ?? source.snapshot?.violations;
  const errors = status === 'failed' && issues ? issues.map(issue => ({
    code: typeof issue?.code === 'string' ? issue.code : '',
    message: typeof issue?.message === 'string' && issue.message.trim() ? issue.message.trim() : '此项错误缺少说明。',
    objects: objectSummary(issue?.objects),
    actual: displayValue(issue?.actual),
    required: displayValue(issue?.required),
  })) : [];
  // violations 也包含全部校验消息。只过滤旧接口里的副本，同文不同对象的错误都要保留。
  const messages = new Set(errors.map(issue => issue.message));
  const extraNotes = Array.isArray(notes)
    ? notes.filter((note): note is string => typeof note === 'string' && !!note.trim() && !messages.has(note.trim()))
    : null;
  return { status, issues: errors, notes: extraNotes };
}
