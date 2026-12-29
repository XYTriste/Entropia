/**
 * 排考引擎 API
 */

import apiClient from './client';
import type { ApiResponse } from './types';
import type { SchedulerConfig } from '@/types';
import type { ValidationFields } from './validation';
import type { VersionState } from './versionPolicy';

// 请求/响应类型
export interface SchedulerRunRequest {
  course_ids: number[] | null;
  period_id?: number;
  strategy?: 'full' | 'public_only' | 'major_only';
  fixed_teachers_per_room?: 1 | 2;
  max_days?: number;
  enable_max_days_constraint?: boolean;
  enable_day_continuity_constraint?: boolean;
  exam_start_date?: string;
  exam_weeks?: number;
}

export interface SchedulerRunResponse {
  job_id: string;
  status: 'pending' | 'running' | 'completed' | 'failed' | 'completed_with_violations';
  created_at?: string;
  result?: ValidationFields & VersionState & {
    version_id: number;
    version_no: string;
    success: boolean;
    exams_scheduled: number;
    violations: string[];
    solve_time: string;
  } | null;
  error?: string;
}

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
  const { data } = await apiClient.post<ApiResponse<SchedulerRunResponse>>('/scheduler/run', payload, {
    timeout: 330_000,
  });
  return data.data;
}

/**
 * 获取排考状态（轮询）
 */
export async function getSchedulerStatus(jobId: string): Promise<SchedulerRunResponse> {
  const { data } = await apiClient.get<ApiResponse<SchedulerRunResponse>>(`/scheduler/status/${jobId}`);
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
