import { useEffect } from 'react';
import axios from 'axios';
import {
  queryOptions, useIsMutating, useMutation, useQuery, useQueryClient, type QueryClient,
} from '@tanstack/react-query';
import {
  activeJob, cancelScheduler, getLatestJob, getSchedulerStatus, runScheduler, scheduleRequest,
  type SchedulerRunRequest, type SchedulerRunResponse,
} from '@/api/scheduler';

const key = ['scheduler', 'job'] as const;

export function uncertainResponse(error: unknown) {
  const status = axios.isAxiosError(error) ? error.response?.status : undefined;
  return status == null || status >= 500 || status === 408;
}

/** 进入页面先读取本账号最近一次任务。此后只轮询排队或运行中的同一任务。 */
export function jobQuery(client: QueryClient) {
  return queryOptions({
    queryKey: key,
    queryFn: async ({ signal }) => {
      const job = client.getQueryData<SchedulerRunResponse | null>(key);
      if (job && activeJob(job)) {
        try {
          return await getSchedulerStatus(job.job_id, signal);
        } catch (error) {
          if (!axios.isAxiosError(error) || error.response?.status !== 404) throw error;
          // 任务关联的草稿可能已被删除，重新向服务端确认最近记录。
        }
      }
      return getLatestJob(signal);
    },
    retry: false,
    gcTime: 0,
    staleTime: 1000,
    refetchOnMount: 'always',
    networkMode: 'always',
    refetchOnWindowFocus: false,
    refetchInterval: query => {
      if (query.state.error) return uncertainResponse(query.state.error) ? 5000 : false;
      return activeJob(query.state.data) ? 1500 : false;
    },
  });
}

export async function acceptJob(client: QueryClient, job: SchedulerRunResponse) {
  // 取消、提交的结果优先于之前发出、仍在路上的状态查询。
  await client.cancelQueries({ queryKey: key });
  client.setQueryData(key, job);
}

export function useSchedulerJob() {
  const client = useQueryClient();
  const changing = useIsMutating({ mutationKey: key }) > 0;
  const status = useQuery({ ...jobQuery(client), enabled: !changing });
  const job = status.data;
  const running = activeJob(job);
  const versionId = job?.result?.version_id;
  useEffect(() => {
    if (versionId) void client.invalidateQueries({ queryKey: ['versionIndex'] });
  }, [client, versionId]);

  const submit = useMutation({
    mutationKey: key,
    mutationFn: runScheduler,
    networkMode: 'always',
    onSuccess: result => acceptJob(client, result),
    onError: () => client.invalidateQueries({ queryKey: key }),
  });
  const cancel = useMutation({
    mutationKey: key,
    mutationFn: cancelScheduler,
    networkMode: 'always',
    onSuccess: result => acceptJob(client, result),
    onError: () => client.invalidateQueries({ queryKey: key }),
  });
  const unresolved = submit.isError && submit.variables.request_key !== job?.request_key;
  const retryRequest = unresolved && uncertainResponse(submit.error) ? submit.variables : null;
  const disabled = running || changing || status.isPending || status.isError || !!retryRequest;
  const busy = () => client.isMutating({ mutationKey: key }) > 0;

  return {
    job,
    running,
    disabled,
    status,
    submit,
    cancel,
    unresolved,
    retryRequest,
    start(payload: SchedulerRunRequest) {
      if (disabled || busy()) return;
      cancel.reset();
      submit.mutate(scheduleRequest(payload));
    },
    retrySubmission() {
      if (retryRequest && !busy() && !running) submit.mutate(retryRequest);
    },
    stop() {
      if (job && running && !busy()) cancel.mutate(job.job_id);
    },
  };
}
