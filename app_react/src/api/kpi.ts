/**
 * KPI 数据 API
 *
 * 获取仪表盘所需的各项 KPI 指标数据
 */

import apiClient from './client';

import type { GetJSON, Schema } from './contract';

export type KPIDataResponse = Schema['ScheduleKPI'];

/**
 * 获取 KPI 数据
 */
export async function getKPIData(): Promise<KPIDataResponse> {
  const response = await apiClient.get<GetJSON<'/api/kpi/'>>('/kpi/');

  if (response.data.code !== 0) {
    throw new Error(response.data.message || '获取 KPI 数据失败');
  }

  return response.data.data;
}
