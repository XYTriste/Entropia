/**
 * 课程管理 API
 */

import apiClient from './client';
import type { ApiResponse, PaginatedResponse, SearchParams } from './types';
import type { Course } from '@/types';

import type { Schema } from './contract';

export type CourseCreate = Schema['CourseCreate'];
export type CourseUpdate = Schema['CourseUpdate'];

/**
 * 获取课程列表
 */
export async function getCourses(params?: SearchParams & { type?: '公共课' | '专业课'; all?: boolean }): Promise<PaginatedResponse<Course>> {
  const queryParams: Record<string, unknown> = {};
  if (params?.all) {
    queryParams.all = true;
  } else {
    if (params?.page) queryParams.skip = (params.page - 1) * (params.page_size || 10);
    if (params?.page_size) queryParams.limit = params.page_size;
  }
  if (params?.search) queryParams.search = params.search;
  if (params?.type) queryParams.course_type = params.type === '公共课' ? 'public' : 'major';

  const { data } = await apiClient.get<{
    code: number;
    data: { total: number; items: Course[]; skip: number; limit: number };
  }>('/courses/', { params: queryParams });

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
 * 获取单个课程（含关联班级）
 */
export async function getCourse(id: number): Promise<Course> {
  const { data } = await apiClient.get<ApiResponse<Course>>(`/courses/${id}`);
  return data.data;
}

/**
 * 创建课程
 */
export async function createCourse(payload: CourseCreate): Promise<Course> {
  const { data } = await apiClient.post<ApiResponse<Course>>('/courses/', payload);
  return data.data;
}

/**
 * 更新课程
 */
export async function updateCourse(id: number, payload: CourseUpdate): Promise<Course> {
  const { data } = await apiClient.put<ApiResponse<Course>>(`/courses/${id}`, payload);
  return data.data;
}

/**
 * 删除课程
 */
export async function deleteCourse(id: number): Promise<void> {
  await apiClient.delete(`/courses/${id}`);
}
