import type { ImportReport } from '@/api/importExport';

export default function ImportReviewPanel({ report }: { report: ImportReport }) {
  const committed = report.success && report.committed && !report.dry_run;
  const previewPassed = report.dry_run && report.success && !report.committed;
  const warnings = [...new Set([...report.warnings, ...report.sheets.flatMap(s => s.warnings)])];
  const issues = report.issues;
  // 后端 errors 是同一组 issues 的兼容文本，只在没有结构化明细时展示。
  const extraErrors = issues.length ? [] : report.errors;
  const title = committed ? '已确认导入' : previewPassed ? '预检通过，尚未写入' :
    report.dry_run ? '预检未通过，尚未写入' : '导入未完成，请核对报告';

  return (
    <section aria-live="polite" className="space-y-3 text-sm break-words">
      <h3 className={committed || previewPassed ? 'font-medium text-emerald-700 dark:text-emerald-300'
        : 'font-medium text-red-700 dark:text-red-300'}>{title}</h3>
      <p>{report.overall_summary}</p>
      <p>共 {report.total_count} 行 · 有效 {report.valid_count} 行 · 错误 {report.error_count} 项 · 实际写入 {report.success_count} 行</p>
      {!!report.sheets.length && (
        <div className="overflow-auto">
          <table className="w-full text-left text-xs">
            <thead><tr><th>工作表</th><th>总行数</th><th>有效</th><th>错误</th><th>已写入</th></tr></thead>
            <tbody>{report.sheets.map((sheet, i) => (
              <tr key={i} className="border-t border-gray-400/30">
                <td className="py-2">{sheet.sheet_name || sheet.label}</td>
                <td>{sheet.total_count}</td><td>{sheet.valid_count}</td><td>{sheet.error_count}</td><td>{sheet.success_count}</td>
              </tr>
            ))}</tbody>
          </table>
        </div>
      )}
      {!!issues.length && (
        <div className="max-h-72 overflow-auto">
          <table className="w-full text-xs text-left table-fixed">
            <caption className="text-left font-semibold mb-2">请按下列位置修改原文件，再次预检</caption>
            <thead><tr><th className="w-1/4">工作表</th><th className="w-12">行号</th><th className="w-1/5">列名</th><th>问题说明</th></tr></thead>
            <tbody>{issues.map((issue, i) => (
              <tr key={i} className="align-top border-t border-gray-400/30">
                <td className="py-2 pr-1">{issue.sheet_name || issue.entity || '整个文件'}</td>
                <td className="py-2">{issue.row ?? '—'}</td>
                <td className="py-2 pr-1">{issue.column || issue.cell || '—'}
                  {issue.cell && issue.column && issue.cell !== issue.column && <div>{issue.cell}</div>}
                </td>
                <td className="py-2 text-red-700 dark:text-red-300">{issue.message}</td>
              </tr>
            ))}</tbody>
          </table>
        </div>
      )}
      {!!extraErrors.length && <ul className="list-disc pl-5 max-h-44 overflow-auto text-red-700 dark:text-red-300">
        {extraErrors.map((text, i) => <li key={i}>{text}</li>)}
      </ul>}
      {!!warnings.length && <details open className="text-amber-700 dark:text-amber-300">
        <summary>警告（{warnings.length} 条）</summary>
        <ul className="list-disc pl-5 max-h-44 overflow-auto">{warnings.map((text, i) => <li key={i}>{text}</li>)}</ul>
      </details>}
    </section>
  );
}
