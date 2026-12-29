import { useState } from 'react';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { toast } from 'sonner';
import { useAccess } from './SessionGate';
import { requestError } from '@/api/client';
import { switchOfficialVersion, type ScheduleVersion } from '@/api/results';
import { changeRequest, versionAction, versionKind } from '@/api/versionPolicy';
import { mayEdit, type ManagedExam } from '@/api/officialChanges';
import VersionAdjustment from './VersionAdjustment';

type Props = {
  version: ScheduleVersion;
  exams: ManagedExam[];
  edit?: string | null;
  currentRevision?: number;
  officialId?: number | null;
  onComplete: () => void;
};

export default function VersionActions({ version, exams, edit, currentRevision, officialId, onComplete }: Props) {
  const { isAdmin } = useAccess();
  const client = useQueryClient();
  const [target, setTarget] = useState<ScheduleVersion | null>(null);
  const [reason, setReason] = useState('');
  const [confirmed, setConfirmed] = useState(false);
  const action = versionAction(version, isAdmin);
  const title = action === 'rollback' ? '回滚' : '发布';
  const stale = currentRevision !== version.revision || (target && target.revision !== version.revision);
  const body = target && changeRequest(target.revision, reason);

  const refresh = () => client.invalidateQueries({
    predicate: query => query.queryKey[0] !== 'session',
  });
  const close = () => {
    setTarget(null);
    setReason('');
    setConfirmed(false);
  };
  const change = useMutation({
    mutationFn: switchOfficialVersion,
    retry: false,
    onSuccess: async result => {
      close();
      onComplete();
      await refresh();
      toast.success(`正式考表已切换至版本 #${result.version_id}，当前修订 ${result.revision}。`);
    },
    onError: async error => {
      close();
      await refresh();
      toast.error(requestError(error, '无法确认切换结果，请核对最新版本。'), { id: 'access-denied' });
    },
  });

  return (
    <section className="space-y-2 border-t mt-4 pt-3 text-sm break-words">
      <p className="font-medium">
        版本 #{version.id} · {version.version_no} · {versionKind(version.kind)} · {version.period_id ? `批次 #${version.period_id}` : '未托管历史 · 只读'}
        {version.active && ' · 当前生效'}
      </p>
      <p>操作人 {version.operator || '未记录'} · 来源版本 {version.parent_version_id ? '#' + version.parent_version_id : '无'}
        {' '}· 基准修订 {version.base_revision ?? '无'} · 当前修订 {version.revision ?? '未知'}</p>
      {version.reason && <p>操作理由　{version.reason}</p>}
      {version.block_reason && <p className="text-amber-700 dark:text-amber-300">{version.block_reason}</p>}
      {stale && !change.isPending ? (
        <p>版本信息已变化或不可用。
          <button type="button" className="underline" onClick={() => { close(); void refresh(); }}>刷新并重新核对</button>
        </p>
      ) : mayEdit(version, isAdmin, currentRevision, officialId) && exams.length ? (
        <VersionAdjustment key={version.revision} version={version} exams={exams}
          initialAction={edit === 'transfer' && version.adjustable ? 'transfer' : undefined}
          onComplete={onComplete} refresh={refresh} />
      ) : !action ? (
        !version.active && !version.block_reason &&
          <p>{isAdmin ? '此版本只供查看。' : '仅管理员可切换正式考表。'}</p>
      ) : !target ? (
        <button type="button" className="btn-amber px-4 py-2 rounded-xl" disabled={change.isPending}
          onClick={() => setTarget(version)}>{title}此版本…</button>
      ) : (
        <form className="space-y-3 rounded-xl p-4 bg-amber-500/10" onSubmit={event => {
          event.preventDefault();
          if (!body || change.isPending || stale || !confirmed || target.id !== version.id ||
              action !== versionAction(target, isAdmin)) return;
          change.mutate({ action, versionId: target.id, body });
        }}>
          <p className="font-medium">{title}前请核对目标</p>
          <p>本操作将切换正式考表。当前版本 {officialId ? '#' + officialId : '无'}，目标为批次 #{target.period_id} 的
            {target.version_no}（#{target.id}），依据修订 {target.revision}。服务端会再次校验。</p>
          <label className="block">
            {title}理由（1–255 字）
            <textarea required maxLength={255} value={reason} className="form-input-glass w-full rounded-xl p-2 mt-1"
              onChange={event => setReason(event.target.value)} disabled={change.isPending} />
          </label>
          <label className="flex gap-2">
            <input type="checkbox" required checked={confirmed} disabled={change.isPending}
              onChange={event => setConfirmed(event.target.checked)} />
            已核对批次和版本，确认变更正式考表
          </label>
          <div className="flex flex-wrap gap-3">
            <button type="button" disabled={change.isPending} className="underline" onClick={close}>取消</button>
            <button type="submit" disabled={!confirmed || !body || change.isPending}
              className="btn-amber rounded-xl px-4 py-2 disabled:opacity-50">
              {change.isPending ? '正在重新校验…' : `确认${title}`}
            </button>
          </div>
        </form>
      )}
    </section>
  );
}
