import { useState } from 'react';
import { useMutation, useQuery } from '@tanstack/react-query';
import { toast } from 'sonner';
import apiClient, { requestError } from '@/api/client';
import type { ScheduleVersion } from '@/api/results';
import { actions, adjustment, type Action, type Choice, type ManagedExam } from '@/api/officialChanges';
import { getTimeSlots } from '@/api/timeSlots';

type Option = { id: number; name: string };
type Change = NonNullable<ReturnType<typeof adjustment>>;

function SelectField({ label, options, value, choose }: {
  label: string; options: Option[]; value?: number; choose: (id: number) => void;
}) {
  return (
    <label className="block min-w-0">{label}
      <select required className="form-input-glass rounded-xl w-full mt-1" value={value ?? ''}
        onChange={e => choose(Number(e.target.value))}>
        <option disabled value="">{options.length ? '请选择' : '暂无可用选项'}</option>
        {options.map(item => <option value={item.id} key={item.id}>#{item.id} · {item.name}</option>)}
      </select>
    </label>
  );
}

async function targets(action: Action, periodId: number) {
  if (action === 'move') return (await getTimeSlots(periodId)).filter(s => !!s.examDate);
  const path = action === 'room' ? '/classrooms/' : '/teachers/';
  const { data } = await apiClient.get<{ data: { items: (Option & { max_slots?: number })[] } }>(path, {
    params: { all: true, is_active: true },
  });
  return data.data.items.filter(item => item.max_slots !== 0).map(({ id, name }) => ({ id, name }));
}

const examOption = (exam: ManagedExam) => ({
  id: exam.exam_id,
  name: [exam.course_name, exam.exam_label, exam.exam_date, exam.slot_code, exam.is_locked ? '已锁定' : ''].filter(Boolean).join(' '),
});
const teachers = (exam?: ManagedExam) => exam?.teachers.map(t => ({
  id: t.teacher_id, name: t.teacher_name + (t.role === 'patrol' ? '（巡考）' : '（固定）'),
})) ?? [];

export default function VersionAdjustment({ version, exams, initialAction, refresh, onComplete }: {
  version: ScheduleVersion;
  exams: ManagedExam[];
  initialAction?: Action;
  refresh: () => Promise<void>;
  onComplete: () => void;
}) {
  const [selection, setSelection] = useState<Choice | null>(initialAction ? { action: initialAction } : null);
  const [reason, setReason] = useState('');
  const [confirmed, setConfirmed] = useState(false);
  const update = (choice: Choice | null) => {
    setSelection(choice);
    setConfirmed(false);
    if (!choice || choice.action !== selection?.action) setReason('');
  };
  const action = selection?.action;
  const exam = exams.find(e => e.exam_id === selection?.examId);
  const other = exams.find(e => e.exam_id === selection?.otherExamId);
  const available = exams.filter(e => !e.is_locked || action === 'lock');
  const fromTeacher = action === 'transfer' || action === 'batch' || action === 'swap';
  const needTarget = fromTeacher || action === 'room' || action === 'move';
  const options = useQuery({
    queryKey: ['adjustmentTargets', version.period_id, action],
    queryFn: () => targets(action!, version.period_id!),
    enabled: !!exam && needTarget && action !== 'swap',
  });
  const targetsList = action === 'swap' ? teachers(other) : options.data ?? [];
  const request = selection && adjustment(version, exams, selection, reason);
  const canSubmit = !!request && confirmed && (!needTarget || (!options.isError &&
    targetsList.some(option => option.id === selection?.targetId)));
  const save = useMutation({
    retry: false,
    mutationFn: async (change: Change) => {
      const { data } = await apiClient.post<{ data: { version_id: number; revision: number } }>(change.path, change.body);
      return data.data;
    },
    onSuccess: async result => {
      update(null);
      onComplete();
      await refresh();
      toast.success(`调整已生效，正式版本 #${result.version_id}，修订 ${result.revision}。`);
    },
    onError: async err => {
      update(null);
      await refresh();
      toast.error(requestError(err, '请核对操作结果和最新版本。'), { id: 'access-denied' });
    },
  });

  return (
    <form className="space-y-3" onSubmit={e => {
      e.preventDefault();
      if (canSubmit && request && !save.isPending) save.mutate(request);
    }}>
      <fieldset className="space-y-3" disabled={save.isPending}>
        <label className="block">调整正式考表
          <select className="form-input-glass w-full rounded-xl mt-1" value={action ?? ''}
            onChange={e => update(e.target.value ? { action: e.target.value as Action } : null)}>
            <option value="">请选择操作</option>
            {Object.entries(actions).map(([key, name]) => (key === 'undo' ? version.undoable : version.adjustable) &&
              <option key={key} value={key}>{name}</option>)}
          </select>
        </label>
        {selection && (
          <div className="space-y-3 bg-amber-500/10 p-4 rounded-xl">
            <p>批次 #{version.period_id} · 当前版本 #{version.id} · 修订 {version.revision}。提交后将重新校验并生成新的正式版本。</p>
            {selection.action === 'undo'
              ? <p>撤销本次调整，恢复版本 #{version.parent_version_id} 的安排。</p>
              : <SelectField label="考试场次" options={available.map(examOption)} value={selection.examId}
                  choose={examId => update({ action: selection.action, examId })} />}
            {exam && action === 'lock' && <p>将{exam.is_locked ? '解锁' : '锁定'}所选场次。重排时同课程 A、B 卷一并保留。</p>}
            {exam && action === 'room' && <SelectField label="原考场" value={selection.sourceId}
              options={exam.classrooms.map(r => ({ id: r.classroom_id, name: r.classroom_name }))}
              choose={sourceId => update({ ...selection, sourceId, targetId: undefined })} />}
            {exam && fromTeacher && <SelectField label="原监考教师" options={teachers(exam)} value={selection.sourceId}
              choose={sourceId => update({ ...selection, sourceId, targetId: undefined })} />}
            {exam && action === 'swap' && <SelectField label="对方考试场次" value={selection.otherExamId}
              options={available.filter(e => e.exam_id !== exam.exam_id).map(examOption)}
              choose={otherExamId => update({ ...selection, otherExamId, targetId: undefined })} />}
            {exam && needTarget && (options.isError
              ? <button type="button" className="underline" onClick={() => options.refetch()}>无法读取选项，点此重试</button>
              : <SelectField label={action === 'room' ? '新考场' : action === 'move' ? '新时段' : '接任教师'}
                  options={targetsList.filter(o => o.id !== (action === 'move' ? exam.time_slot_id : selection.sourceId))}
                  value={selection.targetId} choose={targetId => update({ ...selection, targetId })} />)}
            {(fromTeacher || action === 'patrol') && <p>巡考按同一半天整体调整。{action === 'batch' && '本次将转交原教师在本批次的全部监考安排。'}</p>}
            <label className="block">操作理由（1–255 字）
              <textarea required maxLength={255} className="form-input-glass rounded-xl p-2 mt-1 w-full"
                value={reason} onChange={e => setReason(e.target.value)} />
            </label>
            <label className="flex gap-2"><input required type="checkbox" checked={confirmed}
              onChange={e => setConfirmed(e.target.checked)} />已核对影响范围，确认变更正式考表</label>
            <div className="flex gap-4">
              <button type="button" className="underline" onClick={() => update(null)}>取消</button>
              <button className="btn-amber px-4 py-2 rounded-xl disabled:opacity-50" disabled={!canSubmit} type="submit">
                {save.isPending ? '正在重新校验…' : '确认' + actions[selection.action]}
              </button>
            </div>
          </div>
        )}
      </fieldset>
    </form>
  );
}
