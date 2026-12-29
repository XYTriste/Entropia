import { validationLabel, type readDraftReview } from '@/api/validation';

export default function EngineNotes({ review }: { review: ReturnType<typeof readDraftReview> }) {
  const { status, issues, notes } = review;
  const color = status === 'failed' ? 'text-red-700 dark:text-red-300'
    : status === 'passed' ? 'text-emerald-700 dark:text-emerald-300' : 'text-amber-700 dark:text-amber-300';

  return (
    <section className="space-y-2 text-sm break-words">
      <p className={`font-medium ${color}`}>{validationLabel(status)} · 暂停发布和回滚</p>
      <p>{status === 'unverified'
        ? '缺少可用的独立校验报告，冲突情况未知。'
        : '校验仅覆盖生成当时选定的课程，可能只含部分考试。即使通过也不能发布，现行考表保持不变。'}</p>
      {status === 'failed' && (issues.length ? (
        <details open>
          <summary className="cursor-pointer font-medium">校验错误（{issues.length} 项）</summary>
          <ol className="list-decimal pl-6 mt-2 space-y-2 max-h-64 overflow-auto">
            {issues.map((issue, index) => (
              <li key={index}>
                {issue.message} {issue.code && <code className="text-xs opacity-75">{issue.code}</code>}
                {issue.objects && <p className="mt-1 text-xs opacity-80">{issue.objects}</p>}
                <p className="mt-1 flex flex-wrap gap-x-5 text-xs">
                  <span>实际值 <strong>{issue.actual}</strong></span>
                  <span>要求 <strong>{issue.required}</strong></span>
                </p>
              </li>
            ))}
          </ol>
        </details>
      ) : <p>未能读取错误明细，请核对草稿。</p>)}
      {notes === null ? <p>无法读取该版本的引擎提示。</p> : notes.length ? (
        <details open>
          <summary className="cursor-pointer">引擎提示（{notes.length} 条）</summary>
          <ul className="list-disc pl-5 mt-2 space-y-1 max-h-56 overflow-auto">
            {notes.map((note, index) => <li key={index}>{note}</li>)}
          </ul>
        </details>
      ) : <p>没有其他引擎提示。</p>}
    </section>
  );
}
