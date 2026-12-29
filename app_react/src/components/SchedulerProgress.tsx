import { Clock, Loader2 } from 'lucide-react';
import { Link } from 'react-router-dom';
import { activeJob, type SchedulerRunResponse } from '@/api/scheduler';

const labels = {
  pending: '等待排考',
  running: '正在排考',
  completed: '排考完成',
  completed_with_violations: '排考完成，存在待核对问题',
  cancelled: '任务已取消',
  failed: '排考失败',
  timed_out: '排考超时',
};

export default function SchedulerProgress({ job, periodId, cancelling, onCancel }: {
  job: SchedulerRunResponse;
  periodId?: number;
  cancelling: boolean;
  onCancel: () => void;
}) {
  const busy = activeJob(job);
  return (
    <section aria-label="最近排考任务" className="glass-card rounded-3xl p-5 mb-5 space-y-3 text-sm">
      <div className="flex flex-wrap gap-3 items-center justify-between">
        <h2 className="font-medium flex gap-2 items-center">
          {busy ? <Loader2 size={16} className="animate-spin" /> : <Clock size={16} />}
          最近任务 · {job.period_id ? `批次 #${job.period_id}` : '未绑定批次'}
        </h2>
        <span className="text-xs opacity-80">提交时间 {new Date(job.created_at).toLocaleString('zh-CN')}</span>
      </div>
      <div aria-live="polite" className="flex gap-3 justify-between">
        <span>{labels[job.status]}{job.stage && job.stage !== labels[job.status] && ` · ${job.stage}`}</span>
        <span className="font-medium">{job.progress}%</span>
      </div>
      <progress aria-label="排考进度" max="100" value={job.progress}
        className="block w-full h-2 rounded-lg overflow-hidden accent-[#6B9B8A]" />
      {job.error && <p role="alert" className="text-red-700 dark:text-red-300 break-words">{job.error}</p>}
      {busy && <p className="text-xs opacity-80">任务按提交时的参数运行。刷新后可继续查看进度和取消排考。</p>}
      {job.period_id && job.period_id !== periodId && (
        <p className="text-amber-700 dark:text-amber-300">
          此任务属于批次 #{job.period_id}，与下方表单分开显示。
        </p>
      )}
      <div className="flex flex-wrap gap-3 justify-between items-center">
        <span className="text-xs opacity-80 break-all">任务编号 {job.job_id}</span>
        {busy ? (
          <button type="button" onClick={onCancel} disabled={cancelling}
            className="border border-current rounded-xl px-4 py-2 disabled:opacity-50 text-red-700 dark:text-red-300">
            {cancelling ? '正在请求取消…' : '取消排考'}
          </button>
        ) : job.result && (
          <Link className="underline" to={`/results?version=${job.result.version_id}`}>
            查看版本 {job.result.version_no}
          </Link>
        )}
      </div>
    </section>
  );
}
