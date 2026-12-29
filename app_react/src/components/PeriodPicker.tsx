import { useState } from 'react';
import { toast } from 'sonner';
import { requestError } from '@/api/client';
import { useGenerateTimeSlots, type usePeriodSelection } from '@/hooks/useTimeSlots';
import { useAccess } from './SessionGate';

export default function PeriodPicker({ selection, disabled = false }: {
  selection: ReturnType<typeof usePeriodSelection>;
  disabled?: boolean;
}) {
  const { canWrite, isAdmin } = useAccess();
  const { period, periods, selectPeriod, isLoading, error, creating, refetch } = selection;
  const [startDate, setStartDate] = useState('');
  const [weeks, setWeeks] = useState(1);
  const generate = useGenerateTimeSlots();
  const newPeriod = periods.length > 0;
  const canCreate = newPeriod ? isAdmin : canWrite;

  if (isLoading) return <p>正在读取考试批次…</p>;
  if (error) return <p>无法读取考试批次。<button type="button" className="underline" onClick={() => refetch()}>重试</button></p>;

  const create = () => {
    if (!canCreate || !startDate || new Date(startDate).getUTCDay() !== 1) {
      toast.warning('请将考试起始日期设为周一。');
      return;
    }
    generate.mutate({ startDate, weeks, newPeriod }, {
      onSuccess: data => {
        if (!data.period_id) {
          toast.warning('没有收到批次编号，请刷新并重新核对考试日历。');
          return;
        }
        selectPeriod(data.period_id);
        toast.success(`已选择批次 #${data.period_id}，共 ${data.total} 个时段。`);
      },
      onError: err => toast.error(requestError(err, '无法生成考试日历。')),
    });
  };

  return (
    <fieldset className="space-y-2 text-sm" disabled={disabled || generate.isPending}>
      <legend className="font-medium mb-2">考试批次</legend>
      <select aria-label="考试批次" className="form-input-glass rounded-xl w-full"
        value={creating && canCreate ? '0' : period?.id ?? ''}
        onChange={e => selectPeriod(Number(e.target.value))}>
        <option disabled value="">{newPeriod ? '请选择考试批次' : '暂无托管批次'}</option>
        {periods.map(item => (
          <option value={item.id} key={item.id}>
            #{item.id} · {item.start_date} 起 {item.weeks} 周
            {item.active_version_id ? ` · 已发布 #${item.active_version_id}` : ''}
          </option>
        ))}
        {canCreate && <option value="0">{newPeriod ? '另建考试批次' : '生成首个批次'}</option>}
      </select>
      {creating && canCreate && (
        <>
          <div className="flex flex-wrap gap-2">
            <input aria-label="起始周一" className="form-input-glass rounded-xl min-w-0" type="date"
              value={startDate} onChange={e => setStartDate(e.target.value)} />
            <select aria-label="考试周数" className="form-input-glass rounded-xl"
              value={weeks} onChange={e => setWeeks(Number(e.target.value))}>
              {[1, 2, 3, 4].map(n => <option key={n} value={n}>{n} 周</option>)}
            </select>
            <button type="button" className="btn-amber px-4 py-2 rounded-xl disabled:opacity-50"
              disabled={!startDate} onClick={create}>
              {generate.isPending ? '生成中…' : newPeriod ? '新建独立批次' : '生成首个批次'}
            </button>
          </div>
          <p className="text-xs opacity-80">起始日期须为周一。新批次不能与已有日历重叠，也不会覆盖原有考表。</p>
        </>
      )}
    </fieldset>
  );
}
