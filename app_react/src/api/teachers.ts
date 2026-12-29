/**
 * 教师管理 API
 */

import apiClient from './client';
import type { ApiResponse, PaginatedResponse, SearchParams } from './types';
import type { Teacher } from '@/types';

import type { Schema } from './contract';

export type TeacherFormData = Pick<Schema['TeacherCreate'], 'name' | 'teacher_type' | 'max_slots'>;
export type TeacherUpdate = Pick<Schema['TeacherUpdate'], 'name' | 'teacher_type' | 'max_slots'>;

/**
 * 获取教师列表
 * @param all=true 时忽略分页，返回所有数据
 */
export async function getTeachers(params?: SearchParams & { all?: boolean }): Promise<PaginatedResponse<Teacher>> {
  const queryParams: Record<string, unknown> = {};
  if (params?.all) {
    queryParams.all = true;
  } else {
    if (params?.page) queryParams.skip = (params.page - 1) * (params.page_size || 10);
    if (params?.page_size) queryParams.limit = params.page_size;
  }
  if (params?.search) queryParams.search = params.search;
  if (params?.ordering) queryParams.ordering = params.ordering;

  const { data } = await apiClient.get<{
    code: number;
    message: string;
    data: { total: number; items: Teacher[]; skip: number; limit: number };
  }>('/teachers/', { params: queryParams });
  
  const page = params?.page ?? 1;
  const page_size = params?.page_size ?? 10;
  return {
    items: data.data.items,
    total: data.data.total,
    page,
    page_size,
    total_pages: params?.all ? 1 : Math.ceil(data.data.total / page_size),
  };
}

/**
 * 获取单个教师
 */
export async function getTeacher(id: number): Promise<Teacher> {
  const { data } = await apiClient.get<ApiResponse<Teacher>>(`/teachers/${id}`);
  return data.data;
}

/**
 * 创建教师
 */
export async function createTeacher(payload: TeacherFormData): Promise<Teacher> {
  const { data } = await apiClient.post<ApiResponse<Teacher>>('/teachers/', payload);
  return data.data;
}

/**
 * 更新教师
 */
export async function updateTeacher(id: number, payload: TeacherUpdate): Promise<Teacher> {
  const { data } = await apiClient.put<ApiResponse<Teacher>>(`/teachers/${id}`, payload);
  return data.data;
}

/**
 * 获取教师详情（含监考安排）
 */
interface DutyTime {
  date: string;
  exam_date: string | null;
  time_slot: string;
  slot_code: string;
}

export interface TeacherExamData {
  teacher_id: number;
  teacher_name: string;
  current_slots: number;
  max_slots: number;
  fixed_count: number;
  patrol_count: number;
  fixed_exams: Array<DutyTime & {
    exam_id: number;
    course_name: string;
    course_type: string;
    exam_paper: string;
    assigned_classroom: string | null;
    assigned_student_count: number;
    assigned_classes: { class_name: string; student_count: number }[];
  }>;
  patrol_exams: DutyTime[];
}

export async function getTeacherExams(id: number) {
  const { data } = await apiClient.get<ApiResponse<TeacherExamData>>(`/teachers/${id}/exams`);
  return data.data;
}

/**
 * 删除教师
 */
export async function deleteTeacher(id: number): Promise<void> {
  await apiClient.delete(`/teachers/${id}`);
}
