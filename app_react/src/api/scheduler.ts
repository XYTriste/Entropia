/**
 * 排考引擎 API
 */

import apiClient from './client';
import type { ApiResponse } from './types';
import type { SchedulerConfig } from '@/types';
import type { GetJSON, PostJSON, Schema } from './contract';

export type SchedulerRunRequest = Schema['ScheduleRunRequest'];
export type SchedulerRunResponse = Schema['ScheduleJob'];

export function activeJob(job?: SchedulerRunResponse | null) {
  return job?.status === 'pending' || job?.status === 'running';
}

/** 同一次提交及其重试使用同一编号。服务端按当前账号校验编号和请求内容。 */
export function scheduleRequest(payload: SchedulerRunRequest): SchedulerRunRequest {
  const key = crypto.randomUUID?.() ?? Array.from(crypto.getRandomValues(new Uint8Array(16)),
    n => n.toString(16).padStart(2, '0')).join('');
  return { ...payload, request_key: key };
}

function checkedJob(job: SchedulerRunResponse, expectedId?: string) {
  if (!job?.job_id || (expectedId && expectedId !== job.job_id) || typeof job.stage !== 'string' ||
      !Number.isFinite(job.progress) || job.progress < 0 || job.progress > 100 ||
      !['pending', 'running', 'failed', 'completed', 'completed_with_violations', 'cancelled', 'timed_out'].includes(job.status) ||
      ((job.status === 'completed' || job.status === 'completed_with_violations') && !job.result)) {
    throw new Error('排考任务响应不完整，请重新核对任务状态。');
  }
  return job;
}

export async function runScheduler(payload: SchedulerRunRequest): Promise<SchedulerRunResponse> {
  const { data } = await apiClient.post<PostJSON<'/api/scheduler/run'>>('/scheduler/run', payload);
  return checkedJob(data.data);
}

export async function getLatestJob(signal?: AbortSignal) {
  const { data } = await apiClient.get<GetJSON<'/api/scheduler/latest'>>('/scheduler/latest', { signal });
  return data.data === null ? null : checkedJob(data.data);
}

export async function getSchedulerStatus(jobId: string, signal?: AbortSignal) {
  const { data } = await apiClient.get<GetJSON<'/api/scheduler/status/{job_id}'>>(
    `/scheduler/status/${encodeURIComponent(jobId)}`, { signal }
  );
  return checkedJob(data.data, jobId);
}

export async function cancelScheduler(jobId: string) {
  const { data } = await apiClient.post<PostJSON<'/api/scheduler/cancel/{job_id}'>>(
    `/scheduler/cancel/${encodeURIComponent(jobId)}`
  );
  return checkedJob(data.data, jobId);
}

/**
 * 获取排考配置
 */
export async function getSchedulerConfig(): Promise<SchedulerConfig> {
  const { data } = await apiClient.get<ApiResponse<SchedulerConfig>>('/scheduler/config');
  return data.data;
}

/**
 * 保存排考配置
 */
export async function saveSchedulerConfig(config: Partial<SchedulerConfig>): Promise<SchedulerConfig> {
  const { data } = await apiClient.put<ApiResponse<SchedulerConfig>>('/scheduler/config', config);
  return data.data;
}

/**
 * 仅允许管理员删除无关联记录的草稿。
 */
export async function deleteScheduleVersion(versionId: number): Promise<{ deleted_exams: number }> {
  const { data } = await apiClient.delete<ApiResponse<{ deleted_exams: number }>>(
    `/scheduler/versions/${versionId}`
  );
  return data.data;
}
