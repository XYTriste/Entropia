import { useAccess } from '@/components/SessionGate';
import { useState, useRef } from 'react';
import {
  Upload,
  Download,
  FileSpreadsheet,
  FileJson,
  FileCode,
  Trash2,
  ChevronDown,
  AlertCircle,
  Loader2,
  X,
  Users,
} from 'lucide-react';
import { toast } from 'sonner';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import {
  downloadTemplate, previewImport, commitImport, canConfirmImport, exportSchedule, clearAllData,
  importExportError, type ImportEntity, type ImportReview, type ExportFormat,
} from '@/api/importExport';
import { getVersionIndex } from '@/api/results';
import { versionKind } from '@/api/versionPolicy';
import { validationLabel } from '@/api/validation';
import ImportReviewPanel from '@/components/ImportReviewPanel';

const importTypes: Array<{ key: ImportEntity | 'all-in-one'; label: string }> = [
  { key: 'all-in-one', label: '全量级联导入' },
  { key: 'teachers', label: '教师' },
  { key: 'classrooms', label: '教室' },
  { key: 'courses', label: '课程' },
  { key: 'classes', label: '班级' },
  { key: 'students', label: '学生' },
  { key: 'majors', label: '专业' },
  { key: 'course-classes', label: '课程-班级' },
  { key: 'time-slots', label: '时段' },
];

export default function ImportExportView() {
  const { canWrite, canExport, isAdmin } = useAccess();
  const [importType, setImportType] = useState<ImportEntity | 'all-in-one'>('teachers');
  const [uploadedFile, setUploadedFile] = useState<File | null>(null);
  const [phase, setPhase] = useState<'preview' | 'commit' | null>(null);
  const [review, setReview] = useState<ImportReview | null>(null);
  const [confirmed, setConfirmed] = useState(false);
  const [failure, setFailure] = useState('');
  const [showClearModal, setShowClearModal] = useState(false);
  const [clearing, setClearing] = useState(false);
  const [exporting, setExporting] = useState<ExportFormat | null>(null);
  const [versionId, setVersionId] = useState<number | null>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const client = useQueryClient();
  const versions = useQuery({ queryKey: ['versionIndex'], queryFn: getVersionIndex, enabled: canExport });
  const selected = versions.data?.items.find(v => v.id === versionId);
  const missingVersion = versionId !== null && (!selected || versions.isError);
  const busy = phase !== null || clearing;
  const ready = canConfirmImport(review, importType, uploadedFile);
  const refresh = () => client.invalidateQueries({ predicate: q => q.queryKey[0] !== 'session' });

  const chooseFile = (file: File | null) => {
    if (busy) return;
    setConfirmed(false);
    setReview(null);
    setFailure('');
    if (fileInputRef.current) fileInputRef.current.value = '';
    if (file && !/\.xlsx$/i.test(file.name)) {
      setFailure('请选择 .xlsx 格式的文件。');
      setUploadedFile(null);
      return;
    }
    setUploadedFile(file);
  };
  const handleDrop = (event: React.DragEvent) => {
    event.preventDefault();
    if (event.dataTransfer.files.length) chooseFile(event.dataTransfer.files[0]);
  };
  const handleFileSelect = (event: React.ChangeEvent<HTMLInputElement>) => {
    if (event.target.files?.length) chooseFile(event.target.files[0]);
  };
  const handleDownloadTemplate = async (type: typeof importType) => {
    try {
      await downloadTemplate(type);
    } catch (error) {
      toast.error(importExportError(error, '无法下载模板。'));
    }
  };

  const runImport = async (step: 'preview' | 'commit') => {
    if (busy || !canWrite || !uploadedFile) return;
    const input = { entity: importType, file: uploadedFile };
    if (step === 'commit' && (!ready || !confirmed || !review)) return;
    setPhase(step);
    setFailure('');
    setConfirmed(false);
    setReview(null);
    try {
      const report = step === 'commit' && review
        ? await commitImport(review, input.entity, input.file)
        : await previewImport(input);
      setReview({ ...input, report });
      if (report.committed && report.success) {
        toast.success(`已写入 ${report.success_count} 行。`);
        setUploadedFile(null);
        await refresh();
      }
    } catch (error) {
      const hint = step === 'commit' ? '请先核对基础数据，避免重复提交。' : '请检查模板和文件内容。';
      setFailure(importExportError(error, '请求未完成。') + ' ' + hint);
      if (step === 'commit') await refresh();
    } finally {
      setPhase(null);
    }
  };

  const handleClearData = async () => {
    if (!isAdmin || busy) return;
    setClearing(true);
    try {
      await clearAllData();
      setShowClearModal(false);
      setReview(null);
      setConfirmed(false);
      await refresh();
      toast.success('基础资料已清空。');
    } catch (error) {
      toast.error(importExportError(error, '清除失败。'), { id: 'access-denied' });
    } finally {
      setClearing(false);
    }
  };
  const handleExport = async (format: ExportFormat) => {
    if (!canExport || exporting || missingVersion) return;
    setExporting(format);
    try {
      await exportSchedule(format, versionId, selected?.status);
      toast.success('文件已生成，请核对导出版本。');
    } catch (error) {
      toast.error(importExportError(error, '导出失败，请核对所选版本。'), { id: 'access-denied' });
    } finally {
      setExporting(null);
    }
  };

  return (
    <div className="page-container px-4 md:px-6">
      {/* 清除确认弹窗 */}
      {isAdmin && showClearModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50">
          <div className="glass-card rounded-2xl p-6 w-[420px] space-y-4">
            <div className="flex items-center gap-3">
              <div className="w-10 h-10 rounded-full bg-[#C27A63]/10 flex items-center justify-center">
                <AlertCircle size={20} className="text-[#C27A63]" />
              </div>
              <h3 className="text-base font-medium text-[#1F2328] dark:text-[#E6EDF3]">
                确认清除基础资料
              </h3>
            </div>
            <p className="text-sm text-[#8C959F] dark:text-[#8B949E]">
              仅在没有考表和版本时可清空基础资料。保留全部时段、配置和操作日志。
              <strong className="text-[#C27A63]">清空后无法恢复。</strong>
            </p>
            <div className="flex gap-3 pt-2">
              <button
                onClick={() => setShowClearModal(false)}
                className="flex-1 btn-secondary text-sm"
              >
                取消
              </button>
              <button
                onClick={handleClearData}
                disabled={clearing}
                className="flex-1 btn-red text-sm flex items-center justify-center gap-2"
              >
                {clearing ? <Loader2 size={14} className="animate-spin" /> : <Trash2 size={14} />}
                确认清除
              </button>
            </div>
          </div>
        </div>
      )}

      <div className="max-w-[1200px] mx-auto grid grid-cols-1 md:grid-cols-2 gap-4 md:gap-6">
        {/* Left: Import */}
        <div className="glass-card rounded-3xl overflow-hidden">
          <div className="px-6 py-4 border-b border-[#F3F4F6] dark:border-[#30363D] flex items-center gap-2">
            <Upload size={18} className="text-[#D4A373]" />
            <h2 className="font-display text-base font-medium text-[#1F2328] dark:text-[#E6EDF3]">{canWrite ? 'Excel 批量导入' : '空白模板下载'}</h2>
          </div>

          <div className="p-6 space-y-6">
            {/* Step 1: Select Type & Templates */}
            <div>
              <div className="text-sm text-[#8C959F] dark:text-[#8B949E] mb-3 flex items-center gap-2">
                <span className="w-5 h-5 rounded-full bg-[#D4A373]/10 text-[#D4A373] text-xs flex items-center justify-center font-medium">1</span>
                选择数据类型并下载空白模板
              </div>

              {/* 下拉选择 */}
              <div className="relative mb-4">
                <select
                  value={importType}
                  aria-label="导入类型" disabled={busy}
                  onChange={e => {
                    chooseFile(null);
                    setImportType(e.target.value as typeof importType);
                  }}
                  className="form-input-glass rounded-xl appearance-none w-full pr-10 text-sm"
                >
                  {importTypes.map((t) => (
                    <option key={t.key} value={t.key}>{t.label}</option>
                  ))}
                </select>
                <ChevronDown size={14} className="absolute right-3 top-1/2 -translate-y-1/2 text-[#C8CDD3] dark:text-[#484F58] pointer-events-none" />
              </div>

              {importType === 'all-in-one' &&
                <p className="mb-3 text-xs">全量文件需保留全部 7 张标准工作表。整份文件检查通过后才能提交。</p>}
              <div className="grid grid-cols-3 gap-2">
                {importTypes.map((t) => (
                  <button
                    key={t.key}
                    onClick={() => handleDownloadTemplate(t.key)}
                    className={`px-3 py-2 rounded-xl text-xs transition-all ${
                      importType === t.key
                        ? 'bg-[#D4A373]/10 text-[#D4A373]'
                        : 'bg-white/60 dark:bg-[#21262D]/80 text-[#8C959F] dark:text-[#8B949E] hover:bg-[#F9FAFB] dark:hover:bg-[#21262D]'
                    }`}
                  >
                    {t.label}模板
                  </button>
                ))}
                {isAdmin && <button
                  disabled={busy}
                  onClick={() => setShowClearModal(true)}
                  className="px-3 py-2 rounded-xl text-xs bg-[#C27A63]/5 text-[#C27A63] hover:bg-[#C27A63]/10 transition-all"
                >
                  清空基础资料
                </button>}
              </div>
            </div>

            {/* Step 2: Upload */}
            {canWrite ? <div>
              <div className="text-sm text-[#8C959F] dark:text-[#8B949E] mb-3 flex items-center gap-2">
                <span className="w-5 h-5 rounded-full bg-[#D4A373]/10 text-[#D4A373] text-xs flex items-center justify-center font-medium">2</span>
                填写数据后上传 Excel 文件
              </div>

              <div
                onDrop={handleDrop}
                onDragOver={(e) => e.preventDefault()}
              onClick={() => { if (!busy) fileInputRef.current?.click(); }}
                className="border-2 border-dashed border-[#E5E7EB] dark:border-[#30363D] hover:border-[#D4A373] rounded-2xl p-8 text-center cursor-pointer transition-all hover:bg-[#D4A373]/5"
              >
                <Upload size={32} className="mx-auto mb-3 text-[#C8CDD3] dark:text-[#484F58]" />
                <p className="text-sm text-[#8C959F] dark:text-[#8B949E] mb-1">点击上传或拖拽文件到此处</p>
                <p className="text-xs text-[#C8CDD3] dark:text-[#484F58]">支持 .xlsx 格式</p>
                <input
                  ref={fileInputRef}
                  type="file"
                aria-label="Excel 导入文件"
                  accept=".xlsx"
                disabled={busy}
                onClick={event => event.stopPropagation()}
                  onChange={handleFileSelect}
                  className="hidden"
                />
              </div>

            {/* File Preview */}
            {uploadedFile && (
              <div className="bg-[#F9FAFB] dark:bg-[#21262D] rounded-xl p-4">
                <div className="flex items-center justify-between mb-3">
                  <div className="flex items-center gap-3">
                    <FileSpreadsheet size={20} className="text-[#6B9B8A]" />
                    <div>
                      <div className="text-sm font-medium text-[#1F2328] dark:text-[#E6EDF3]">{uploadedFile.name}</div>
                      <div className="text-xs text-[#8C959F] dark:text-[#8B949E]">{(uploadedFile.size / 1024).toFixed(1)} KB</div>
                    </div>
                  </div>
                  <button
                    aria-label="移除上传文件" disabled={busy} onClick={() => chooseFile(null)}
                    className="w-8 h-8 rounded-lg flex items-center justify-center hover:bg-[#C27A63]/10 text-[#C8CDD3] dark:text-[#484F58] hover:text-[#C27A63] transition-colors"
                  >
                    <X size={14} />
                  </button>
                </div>
                <button
                  onClick={() => runImport('preview')}
                  disabled={busy}
                  className="w-full btn-amber flex items-center justify-center gap-2 text-sm disabled:opacity-50">
                  {phase === 'preview' && <Loader2 size={15} className="animate-spin" />}
                  {phase === 'preview' ? '预检中…' : '预检文件（不写入）'}
                </button>
              </div>
            )}
            </div> : <p className="text-sm">当前账号只能查看资料，无法上传或导入数据。</p>}

            {failure && <p role="alert" className="text-sm text-red-700 dark:text-red-300">{failure}</p>}
            {review && <ImportReviewPanel report={review.report} />}
            {canWrite && (ready || phase === 'commit') && (
              <div className="space-y-3 text-sm bg-amber-500/10 p-4 rounded-xl">
                <h3 className="font-medium">3　核对并确认写入</h3>
                <p>将提交{importTypes.find(t => t.key === importType)?.label}文件「{uploadedFile?.name}」。服务器会再次校验。</p>
                <label className="flex items-center gap-2">
                  <input type="checkbox" checked={confirmed} disabled={busy} onChange={e => setConfirmed(e.target.checked)} />
                  我已核对工作表、行数及警告，确认写入基础数据
                </label>
                <button type="button" className="btn-amber w-full disabled:opacity-50" disabled={!confirmed || busy}
                  onClick={() => runImport('commit')}>
                  {phase === 'commit' ? '正在校验并提交…' : '确认导入'}
                </button>
              </div>
            )}
          </div>
        </div>

        {/* Right: Export */}
        {canExport ? <div className="glass-card rounded-3xl overflow-hidden">
          <div className="px-6 py-4 border-b border-[#F3F4F6] dark:border-[#30363D] flex items-center gap-2">
            <Download size={18} className="text-[#6B9B8A]" />
            <h2 className="font-display text-base font-medium text-[#1F2328] dark:text-[#E6EDF3]">数据导出</h2>
          </div>

          <div className="p-6 space-y-4">
            <label className="block text-sm">导出范围
              <select aria-label="导出范围" className="form-input-glass rounded-xl w-full mt-2"
                value={versionId ?? ''} disabled={exporting !== null}
                onChange={event => setVersionId(Number(event.target.value) || null)}>
                <option value="">现行考表</option>
                {missingVersion && <option value={versionId ?? ''} disabled>所选版本不可用，请重新选择</option>}
                {versions.data?.items.filter(v => !missingVersion || v.id !== versionId).map(v => (
                  <option key={v.id} value={v.id}>
                    #{v.id} · {v.version_no} · {v.active ? '已发布' : v.status === 'draft' ? '草稿' : '历史版本'}
                    {' · '}{versionKind(v.kind)} · {validationLabel(v.validation_status)}
                  </option>
                ))}
              </select>
            </label>
            {versions.isError && <button className="text-sm underline" onClick={() => versions.refetch()}>无法读取版本，点此重试</button>}
            <p className="text-sm text-amber-700 dark:text-amber-300">
              {selected?.period_id && `批次 #${selected.period_id}。`}
              {selected?.status === 'draft' ? '草稿可能仅含部分课程，请勿作为正式考表分发。'
                : selected && !selected.active ? '所选为历史版本，当前安排可能已变化。'
                : '请核对批次并妥善保管文件。'}
              {selected && '快照不完整时无法导出。'}
            </p>
            {/* Excel Export */}
            <button
              onClick={() => handleExport('excel')}
              disabled={exporting !== null || missingVersion}
              className="w-full glass-card rounded-2xl p-5 flex items-center gap-4 text-left hover:-translate-y-0.5 transition-all group cursor-pointer disabled:opacity-50 disabled:cursor-not-allowed"
            >
              <div className="w-12 h-12 rounded-xl bg-[#6B9B8A]/10 flex items-center justify-center flex-shrink-0 group-hover:scale-110 transition-transform">
                {exporting === 'excel' ? (
                  <Loader2 size={22} className="text-[#6B9B8A] animate-spin" />
                ) : (
                  <FileSpreadsheet size={22} className="text-[#6B9B8A]" />
                )}
              </div>
              <div className="flex-1">
                <div className="text-sm font-medium text-[#1F2328] dark:text-[#E6EDF3] group-hover:text-[#6B9B8A] transition-colors">
                  Excel 导出
                </div>
                <div className="text-xs text-[#8C959F] dark:text-[#8B949E]">
                  导出排考结果为Excel文件，含多个工作表
                </div>
              </div>
              <Download size={18} className="text-[#C8CDD3] dark:text-[#484F58] group-hover:text-[#6B9B8A] transition-colors" />
            </button>

            {/* JSON Export */}
            <button
              onClick={() => handleExport('json')}
              disabled={exporting !== null || missingVersion}
              className="w-full glass-card rounded-2xl p-5 flex items-center gap-4 text-left hover:-translate-y-0.5 transition-all group cursor-pointer disabled:opacity-50 disabled:cursor-not-allowed"
            >
              <div className="w-12 h-12 rounded-xl bg-[#6395C3]/10 flex items-center justify-center flex-shrink-0 group-hover:scale-110 transition-transform">
                {exporting === 'json' ? (
                  <Loader2 size={22} className="text-[#6395C3] animate-spin" />
                ) : (
                  <FileJson size={22} className="text-[#6395C3]" />
                )}
              </div>
              <div className="flex-1">
                <div className="text-sm font-medium text-[#1F2328] dark:text-[#E6EDF3] group-hover:text-[#6395C3] transition-colors">
                  JSON 导出
                </div>
                <div className="text-xs text-[#8C959F] dark:text-[#8B949E]">
                  导出完整的排考数据为JSON格式
                </div>
              </div>
              <Download size={18} className="text-[#C8CDD3] dark:text-[#484F58] group-hover:text-[#6395C3] transition-colors" />
            </button>

            {/* SQL Export */}
            <button
              onClick={() => handleExport('sql')}
              disabled={exporting !== null || missingVersion}
              className="w-full glass-card rounded-2xl p-5 flex items-center gap-4 text-left hover:-translate-y-0.5 transition-all group cursor-pointer disabled:opacity-50 disabled:cursor-not-allowed"
            >
              <div className="w-12 h-12 rounded-xl bg-[#9C81AF]/10 flex items-center justify-center flex-shrink-0 group-hover:scale-110 transition-transform">
                {exporting === 'sql' ? (
                  <Loader2 size={22} className="text-[#9C81AF] animate-spin" />
                ) : (
                  <FileCode size={22} className="text-[#9C81AF]" />
                )}
              </div>
              <div className="flex-1">
                <div className="text-sm font-medium text-[#1F2328] dark:text-[#E6EDF3] group-hover:text-[#9C81AF] transition-colors">
                  SQL 导出
                </div>
                <div className="text-xs text-[#8C959F] dark:text-[#8B949E]">
                  导出所选考表的 SQL 文件
                </div>
              </div>
              <Download size={18} className="text-[#C8CDD3] dark:text-[#484F58] group-hover:text-[#9C81AF] transition-colors" />
            </button>

            {/* Teacher Stats Export */}
            <button
              onClick={() => handleExport('teacher-stats')}
              disabled={exporting !== null || missingVersion}
              className="w-full glass-card rounded-2xl p-5 flex items-center gap-4 text-left hover:-translate-y-0.5 transition-all group cursor-pointer disabled:opacity-50 disabled:cursor-not-allowed"
            >
              <div className="w-12 h-12 rounded-xl bg-[#C27A63]/10 flex items-center justify-center flex-shrink-0 group-hover:scale-110 transition-transform">
                {exporting === 'teacher-stats' ? (
                  <Loader2 size={22} className="text-[#C27A63] animate-spin" />
                ) : (
                  <Users size={22} className="text-[#C27A63]" />
                )}
              </div>
              <div className="flex-1">
                <div className="text-sm font-medium text-[#1F2328] dark:text-[#E6EDF3] group-hover:text-[#C27A63] transition-colors">
                  教师监考场次统计表
                </div>
                <div className="text-xs text-[#8C959F] dark:text-[#8B949E]">
                  导出教师监考任务分配矩阵，含日期时段明细
                </div>
              </div>
              <Download size={18} className="text-[#C8CDD3] dark:text-[#484F58] group-hover:text-[#C27A63] transition-colors" />
            </button>

          </div>
        </div> : <div className="glass-card rounded-3xl p-6 text-sm">
          数据导出仅向导出员和管理员开放。空白模板可供所有账号下载。
        </div>}
      </div>
    </div>
  );
}
