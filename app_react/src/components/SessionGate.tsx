import { createContext, useContext, useEffect, useState, type ReactNode } from 'react';
import { useQuery } from '@tanstack/react-query';
import apiClient, { requestError } from '@/api/client';

const labels = { viewer: '只读', operator: '操作员', exporter: '导出员', admin: '管理员' };
interface Identity {
  name: string;
  role: keyof typeof labels;
}
const SessionContext = createContext<Identity | null>(null);

export function useAccess() {
  const user = useContext(SessionContext);
  if (!user) throw new Error('尚未获取当前账号');
  const isAdmin = user.role === 'admin';
  return {
    name: user.name,
    roleLabel: labels[user.role],
    isAdmin,
    canWrite: isAdmin || user.role === 'operator',
    canExport: isAdmin || user.role === 'exporter',
  };
}

async function getSession(): Promise<Identity> {
  const { data } = await apiClient.get<Identity>('/session');
  if (!data?.name || !Object.hasOwn(labels, data.role)) throw new Error('账号信息无效');
  return data;
}

export default function SessionGate({ children }: { children: ReactNode }) {
  // 在启动其他查询前只发一次认证请求。StrictMode 重挂时复用同一查询。
  const { data, error, isFetching, refetch } = useQuery({
    queryKey: ['session'],
    queryFn: getSession,
    retry: false,
    staleTime: Infinity,
    refetchOnReconnect: false,
    retryOnMount: false,
  });
  const [expired, setExpired] = useState(false);
  useEffect(() => {
    const expire = () => setExpired(true);
    window.addEventListener('session-expired', expire);
    return () => window.removeEventListener('session-expired', expire);
  }, []);

  if (data && !expired) {
    return <SessionContext.Provider value={data}>{children}</SessionContext.Provider>;
  }

  const retry = () => {
    // 重新认证时丢弃上个账号在页面内的全部缓存。
    if (expired) window.location.reload();
    else void refetch();
  };
  return (
    <main className="min-h-screen grid place-items-center bg-[var(--page-bg)] p-6">
      <section className="glass-card max-w-md rounded-3xl p-8" aria-live="polite">
        <h1 className="font-display text-xl mb-3">云智排考</h1>
        <p>{isFetching ? '正在验证个人账号…' : expired ? '登录已失效，请重新验证账号。'
          : requestError(error, '无法获取当前账号，请检查服务连接并重试。')}</p>
        {!isFetching && <button className="mt-5 px-4 py-2 rounded-xl bg-[#D4A373] text-black" onClick={retry}>重新验证</button>}
      </section>
    </main>
  );
}
