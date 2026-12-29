/** 排考视图使用 FastAPI 的生成类型。所有明细只查询明确选择的版本。 */
import apiClient from './client';
import type { ApiResponse } from './types';
import { readDraftReview, type ReviewSource } from './validation';
import type { Schema, GetJSON, PostJSON, Query } from './contract';
import type { VersionAction } from './versionPolicy';
import { changeSummary, readManagedExams, type ManagedExam, type RecordedChange } from './officialChanges';

export type OverviewMatrixResponse = Schema['OverviewMatrixResponse'];
export type ClassroomMatrixResponse = Schema['ClassroomMatrixResponse'];
export type PatrolMatrixResponse = Schema['PatrolMatrixResponse'];
export type TeacherGanttItem = Schema['TeacherGanttItem'];
export type TeacherDayDistributionItem = Schema['TeacherDayDistributionItem'];
export type ClassScheduleResponse = Schema['ClassScheduleResponse'];
export type CourseExamsResponse = Schema['CourseExamsResponse'];

// 只汇总所选版本的实际场次，避免使用当前资料替代历史课程和人数。
export function listedCourses(source?: OverviewMatrixResponse) {
  const courses = new Map<number, {
    id: number; name: string; course_type: string; exam_count: number; student_count: number;
  }>();
  for (const day of Object.values(source?.matrix ?? {})) {
    for (const exam of Object.values(day).flat()) {
      const row = courses.get(exam.course_id) ?? {
        id: exam.course_id, name: exam.course_name, course_type: exam.course_type, exam_count: 0, student_count: 0,
      };
      row.exam_count++;
      row.student_count += exam.total_students;
      courses.set(row.id, row);
    }
  }
  return [...courses.values()];
}

function scope(versionId?: number | null): Query<'/api/exams/', 'get'> {
  return versionId == null ? {} : { version_id: versionId };
}

export async function getExamOverviewMatrix(versionId?: number | null) {
  const { data } = await apiClient.get<GetJSON<'/api/exams/overview/matrix'>>(
    '/exams/overview/matrix', { params: scope(versionId) }
  );
  return data.data;
}

export async function getTeacherGanttData(versionId?: number | null) {
  const { data } = await apiClient.get<GetJSON<'/api/exams/teachers/gantt'>>(
    '/exams/teachers/gantt', { params: scope(versionId) }
  );
  return data.data;
}

export async function getClassroomMatrix(versionId?: number | null) {
  const { data } = await apiClient.get<GetJSON<'/api/exams/classrooms/matrix'>>(
    '/exams/classrooms/matrix', { params: scope(versionId) }
  );
  return data.data;
}

export async function getPatrolMatrix(versionId?: number | null) {
  const { data } = await apiClient.get<GetJSON<'/api/exams/patrol/matrix'>>(
    '/exams/patrol/matrix', { params: scope(versionId) }
  );
  return data.data;
}

export async function getClassSchedule(classId: number, versionId?: number | null) {
  const { data } = await apiClient.get<GetJSON<'/api/exams/classes/{class_id}/schedule'>>(
    `/exams/classes/${classId}/schedule`, { params: scope(versionId) }
  );
  return data.data;
}

export async function getBatchClassSchedule(versionId?: number | null) {
  const { data } = await apiClient.get<GetJSON<'/api/exams/classes/batch-schedule'>>(
    '/exams/classes/batch-schedule', { params: scope(versionId) }
  );
  return data.data;
}

export async function getCourseExams(courseId: number, versionId?: number | null) {
  const { data } = await apiClient.get<GetJSON<'/api/exams/{course_id}/exams'>>(
    `/exams/${courseId}/exams`, { params: scope(versionId) }
  );
  return data.data;
}

export async function getTeacherDayDistribution(versionId?: number | null) {
  const { data } = await apiClient.get<GetJSON<'/api/exams/teachers/day-distribution'>>(
    '/exams/teachers/day-distribution', { params: scope(versionId) }
  );
  return data.data;
}

export type ScheduleVersion = Schema['VersionSummary'];

export async function getDraftReview(versionId: number) {
  const { data } = await apiClient.get<ApiResponse<Schema['VersionDetail'] & ReviewSource & {
    snapshot?: { format?: number; exams?: ManagedExam[]; changes?: RecordedChange[] } | null;
  }>>(
    `/scheduler/versions/${versionId}`
  );
  const { snapshot, validation, ...version } = data.data;
  const exams = version.active && snapshot?.format === 4 ? readManagedExams(snapshot.exams) : [];
  const changes = snapshot?.format === 4 ? changeSummary(snapshot.changes) : [];
  return { version, exams, changes, review: readDraftReview(data.data) };
}

export type VersionIndex = Schema['VersionList'];

export async function getVersionIndex() {
  const { data } = await apiClient.get<GetJSON<'/api/scheduler/versions'>>('/scheduler/versions');
  return data.data;
}

export async function switchOfficialVersion({
  action, versionId, body,
}: {
  action: VersionAction;
  versionId: number;
  body: Schema['SwitchRequest'];
}) {
  const { data } = await apiClient.post<PostJSON<'/api/scheduler/apply/{version_id}'> | PostJSON<'/api/scheduler/rollback/{version_id}'>>(`/scheduler/${action}/${versionId}`, body);
  return data.data;
}
