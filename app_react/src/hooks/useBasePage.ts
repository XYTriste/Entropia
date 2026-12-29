import { useEffect, useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import type { BaseDataType } from '@/types';
import { getBasePage, pageKey } from '@/api/basePage';

export function useBasePage<T extends BaseDataType>(
  tab: T, page: number, search: string, enabled = true, periodId?: number,
) {
  const value = search.trim();
  const [settled, setSettled] = useState(value);
  useEffect(() => {
    const timer = setTimeout(() => setSettled(value), 300);
    return () => clearTimeout(timer);
  }, [value]);

  const waiting = value !== settled;
  const query = useQuery({
    // 输入期间不开启中间结果查询，切换页签和页码时取消过期请求。
    queryKey: pageKey(tab, page, settled, periodId),
    queryFn: ({ queryKey, signal }) => getBasePage(tab, queryKey[2], signal),
    enabled: enabled && !waiting,
  });
  // 多批次尚未选择时不能显示从旧缓存中读出的其他批次时段。
  return {
    data: enabled && !waiting ? query.data : undefined,
    error: enabled && !waiting ? query.error : null,
    isLoading: enabled && (waiting || query.isLoading),
    isFetching: enabled && (waiting || query.isFetching),
    refetch: query.refetch,
  };
}
