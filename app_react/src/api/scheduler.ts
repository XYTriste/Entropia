/**
 * 排考引擎 API
 */

import apiClient from './client';
import type { ApiResponse } from './types';
import type { SchedulerConfig } from '@/types';
import type { GetJSON, PostJSON, Schema } from './contract';

export type SchedulerRunRequest = Schema['ScheduleRunRequest'];
export type SchedulerRunResponse = Schema['ScheduleJob'];

export interface SchedulerProgress {
  progress: number;
  current_step: string;
  logs: string[];
  exam_count?: number;
  conflict_count?: number;
}

// SSE 进度回调类型
export type ProgressCallback = (progress: SchedulerProgress) => void;

/**
 * 启动排考
 */
export async function runScheduler(payload: SchedulerRunRequest): Promise<SchedulerRunResponse> {
  const { data } = await apiClient.post<PostJSON<'/api/scheduler/run'>>('/scheduler/run', payload, {
    timeout: 330_000,
  });
  return data.data;
}

/**
 * 获取排考状态（轮询）
 */
export async function getSchedulerStatus(jobId: string): Promise<SchedulerRunResponse> {
  const { data } = await apiClient.get<GetJSON<'/api/scheduler/status/{job_id}'>>(`/scheduler/status/${jobId}`);
  return data.data;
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
