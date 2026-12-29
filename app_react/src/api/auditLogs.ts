import apiClient from './client';
import type { ApiResponse } from './types';

export interface AuditLogParams {
  action?: string;
  operator?: string;
  date_from?: string;
  date_to?: string;
  skip: number;
  limit: number;
}

interface AuditLog {
  id: number;
  operator: string | null;
  action: string;
  operation_type_display: string;
  entity_name: string;
  created_at: string | null;
  old_value: string | null;
  new_value: string | null;
  reason: string | null;
}

export async function getAuditLogs(params: AuditLogParams) {
  const { data } = await apiClient.get<ApiResponse<{ total: number; items: AuditLog[] }>>('/audit-logs/', { params });
  return data.data;
}
