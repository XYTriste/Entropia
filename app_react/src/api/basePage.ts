import type { BaseDataType } from '@/types';
import type { GetJSON, Query } from './contract';
import apiClient from './client';

export const PAGE_SIZE = 10;
type Pages = { [T in BaseDataType]: GetJSON<`/api/${T}/`>['data'] };
export type BaseItems<T extends BaseDataType> = Pages[T]['items'];
export type ClassChoice = BaseItems<'classes'>[number];
export type BasePage = Pages[BaseDataType];

export function pageKey(tab: BaseDataType, page: number, search: string, periodId?: number) {
  // 复用各实体的缓存前缀，新增、删除或导入后分页缓存同步失效。
  const params = { skip: (page - 1) * PAGE_SIZE, limit: PAGE_SIZE,
    ...(search.trim() && { search: search.trim() }),
    ...(tab === 'time-slots' && periodId && { period_id: periodId }),
    ...(tab === 'classes' && search.trim() && { include_major: true }),
  } satisfies Query<`/api/${BaseDataType}/`, 'get'>;
  return [tab === 'time-slots' ? 'timeSlots' : tab, 'page', params] as const;
}

export async function getBasePage<T extends BaseDataType>(
  tab: T, params: ReturnType<typeof pageKey>[2], signal: AbortSignal,
): Promise<Pages[T]> {
  const { data } = await apiClient.get<{code: 0; data: Pages[T]}>(`/${tab}/`, { params, signal });
  return data.data;
}
