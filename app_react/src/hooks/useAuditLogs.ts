import { useQuery } from '@tanstack/react-query';
import { getAuditLogs, type AuditLogParams } from '@/api/auditLogs';

export function useAuditLogs(params: AuditLogParams) {
  return useQuery({
    queryKey: ['auditLogs', params],
    queryFn: () => getAuditLogs(params),
  });
}
