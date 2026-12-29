/**
 * useTimeSlots — 时段管理 hooks
 * 注意：getTimeSlots 返回 TimeSlot[] 而非PaginatedResponse，select 不需要解包
 */
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import * as api from '@/api/timeSlots'

const keys = {
  all: ['timeSlots'] as const,
  lists: () => ['timeSlots', 'list'] as const,
}

export function usePeriodSelection(enabled = true) {
  const [choice, selectPeriod] = useState<number>()
  const query = useQuery({ queryKey: ['timeSlots', 'periods'], queryFn: api.getPeriods, enabled })
  const periods = query.data ?? []
  const period = choice === undefined
    ? (periods.length === 1 ? periods[0] : undefined)
    : periods.find(p => p.id === choice)
  return { periods, period, selectPeriod, creating: choice === 0 || !periods.length,
    isLoading: query.isLoading, error: query.error, refetch: query.refetch }
}

export function useTimeSlots(periodId?: number, enabled = true) {
  return useQuery({
    queryKey: [...keys.lists(), periodId],
    queryFn: () => api.getTimeSlots(periodId),
    enabled,
    // API 直接返回 TimeSlot[]，不需要 select 解包
  })
}

export function useGenerateTimeSlots() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: ({ startDate, weeks, newPeriod }: { startDate: string; weeks: number; newPeriod: boolean }) =>
      api.generateTimeSlots(startDate, weeks, newPeriod),
    onSettled: () => qc.invalidateQueries({ queryKey: keys.all }),
  })
}
