import axios from 'axios';
import apiClient, { requestError } from './client';
import type { ApiResponse } from './types';
import type { GetJSON, PostJSON, Query, Schema } from './contract';

export type ImportEntity = 'teachers' | 'classrooms' | 'students' | 'courses' | 'classes'
  | 'majors' | 'course-classes' | 'time-slots';
export type ImportType = ImportEntity | 'all-in-one';
export type ExportFormat = 'excel' | 'json' | 'sql' | 'teacher-stats';

export type ImportIssue = Schema['ImportIssue'];
export type ImportSheet = Schema['SheetReport'];
export type ImportReport = Schema['ImportReport'];
type ImportResponse = PostJSON<'/api/import-export/import-excel-all'>
  | PostJSON<'/api/import-export/import-excel/{entity}'>;
type ExportParams = Query<'/api/import-export/export/json', 'get'>;

export interface Upload {
  entity: ImportType;
  file: File;
}

export interface ImportReview extends Upload {
  report: ImportReport;
}

export function canConfirmImport(review: ImportReview | null, entity: ImportType, file: File | null) {
  if (!review || review.entity !== entity || review.file !== file) return false;
  const report = review.report;
  return report.success === true && report.dry_run === true && report.committed === false &&
    report.valid_count > 0 && report.error_count === 0 && report.issues.length === 0 && report.errors.length === 0 &&
    report.sheets.every(sheet => sheet.success && sheet.error_count === 0);
}

async function upload({ entity, file }: Upload, dryRun: boolean): Promise<ImportReport> {
  const form = new FormData();
  form.append('file', file);
  const path = entity === 'all-in-one'
    ? '/import-export/import-excel-all'
    : `/import-export/import-excel/${entity}`;
  const { data } = await apiClient.post<ImportResponse>(path, form, {
    params: { dry_run: dryRun } satisfies Query<'/api/import-export/import-excel-all', 'post'>,
    timeout: 180_000,
  });
  const report = data.data;
  if (data.code !== 0 || report?.dry_run !== dryRun || !Array.isArray(report.issues) ||
      !Array.isArray(report.sheets) || !Array.isArray(report.errors) || !Array.isArray(report.warnings)) {
    throw new Error('返回的导入报告不完整，请核对基础数据后再处理。');
  }
  return report;
}

export function previewImport(input: Upload) {
  return upload(input, true);
}

export function commitImport(review: ImportReview, entity: ImportType, file: File | null) {
  if (!canConfirmImport(review, entity, file)) throw new Error('当前文件及类型尚未通过预检。');
  return upload(review, false);
}

export function importExportError(error: unknown, fallback: string) {
  if (!axios.isAxiosError(error) && error instanceof Error) return error.message;
  return requestError(error, fallback);
}

export function downloadBlob(blob: Blob, filename: string) {
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  try {
    link.click();
  } finally {
    link.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }
}

async function fetchBlob(path: string, params?: ExportParams) {
  try {
    const response = await apiClient.get<Blob>(path, { responseType: 'blob', params, timeout: 120_000 });
    return response.data;
  } catch (error) {
    // Axios 在下载失败时也将 FastAPI 的 JSON 错误封装成 Blob。
    const payload = axios.isAxiosError(error) ? error.response?.data : null;
    if (payload instanceof Blob && payload.size < 1_000_000) {
      const info: unknown = await payload.text().then(text => JSON.parse(text)).catch(() => null);
      if (info && typeof info === 'object' && 'detail' in info && typeof info.detail === 'string') {
        throw new Error(info.detail);
      }
    }
    throw error;
  }
}

export async function downloadTemplate(entity: ImportType) {
  const blob = await fetchBlob(`/import-export/templates/${entity}`);
  downloadBlob(blob, `${entity}_template.xlsx`);
}

const formats = {
  excel: { label: '排考结果', extension: 'xlsx' },
  'teacher-stats': { label: '教师监考场次统计表', extension: 'xlsx' },
  json: { label: '排考结果', extension: 'json' },
  sql: { label: '排考结果', extension: 'sql' },
};

// 明确传入的版本不可在异常时退回现行表。
export async function exportSchedule(format: ExportFormat, versionId: number | null, status?: string | null) {
  if (versionId !== null && (!Number.isSafeInteger(versionId) || versionId < 1)) throw new Error('无效版本号。');
  const params: ExportParams | undefined = versionId === null ? undefined : { version_id: versionId };
  const path = `/import-export/export/${format}`;
  let blob: Blob;
  if (format === 'json') {
    const { data } = await apiClient.get<GetJSON<'/api/import-export/export/json'>>(path, { params, timeout: 120_000 });
    if (data.code !== 0 || !Array.isArray(data.data?.exams) || (versionId !== null && data.data.version_id !== versionId)) throw new Error('未收到完整的 JSON 导出内容。');
    blob = new Blob([JSON.stringify(data.data, null, 2)], { type: 'application/json' });
  } else {
    blob = await fetchBlob(path, params);
  }
  const label = status === 'draft' ? '草稿' : status === 'archived' ? '归档' : '版本';
  const scope = versionId === null ? '现行' : label + '_' + versionId;
  const date = new Date().toISOString().slice(0, 10);
  const { label: title, extension } = formats[format];
  downloadBlob(blob, `${title}_${scope}_${date}.${extension}`);
}

export async function clearAllData() {
  const { data } = await apiClient.post<PostJSON<'/api/import-export/clear-data'>>('/import-export/clear-data', { confirm: true, preserve_audit_logs: true });
  return data.data;
}

export async function fillTimeSlotTemplates() {
  const { data } = await apiClient.post<ApiResponse<unknown>>('/import-export/init-time-slots');
  return data.message;
}
