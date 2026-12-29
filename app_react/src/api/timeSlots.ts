/**
 * 时段管理 API
 */

import apiClient from './client';
import type { GetJSON, PostJSON, Schema } from './contract';
import type { TimeSlot } from '@/types';

export type ExamPeriod = Schema['PeriodInfo'];

export async function getPeriods(): Promise<ExamPeriod[]> {
  const { data } = await apiClient.get<GetJSON<'/api/time-slots/periods'>>('/time-slots/periods');
  return data.data.items;
}

export async function getTimeSlots(periodId?: number): Promise<TimeSlot[]> {
  const { data } = await apiClient.get<GetJSON<'/api/time-slots/'>>('/time-slots/', { params: periodId ? { period_id: periodId } : undefined });
  return data.data.items.map(toTimeSlot);
}

export async function getTemplates(signal: AbortSignal) {
  const { data } = await apiClient.get<GetJSON<'/api/time-slots/'>>('/time-slots/', {
    params: { templates_only: true }, signal,
  });
  return data.data.items.map(toTimeSlot);
}

export function toTimeSlot(item: Schema['SlotUsage']): TimeSlot {
  return {
    id: item.id,
    code: item.slot_code,
    name: [item.exam_date || item.day_name, item.slot_code].join(' '),
    startTime: item.start_time,
    endTime: item.end_time,
    dayOfWeek: item.day_of_week,
    periodId: item.period_id ?? undefined,
    isContinuous: item.is_continuous === true,
    examDate: item.exam_date ?? undefined,
    dateLabel: item.date_label ?? undefined,
  };
}

/**
 * 根据起始日期和周数生成考试时段
 */
export async function generateTimeSlots(startDate: string, weeks: number, newPeriod = false) {
  const { data } = await apiClient.post<PostJSON<'/api/time-slots/generate'>>('/time-slots/generate', {
    start_date: startDate,
    weeks,
    new_period: newPeriod,
  } satisfies Schema['TimeSlotGenerateRequest']);
  return data.data;
}
