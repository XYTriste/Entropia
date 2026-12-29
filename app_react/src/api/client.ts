import axios from 'axios';
import { toast } from 'sonner';

// Basic 凭据由浏览器管理。只接受同源路径前缀，本地开发由 Vite 代理 /api。
function apiBase(value?: string) {
  if (!value) return '';
  try {
    const url = new URL(value, window.location.origin);
    if (url.origin === window.location.origin && !url.username && !url.password) {
      const path = url.pathname.replace(/\/+$/, '');
      if (!path.startsWith('//')) return path;
    }
  } catch {
    // 旧配置或无效地址均回到当前站点。
  }
  return '';
}

export const API_BASE_URL = apiBase(import.meta.env.VITE_API_BASE_URL);
export const API_PREFIX = '/api';
const apiClient = axios.create({
  baseURL: API_BASE_URL + API_PREFIX,
  timeout: 30000,
});

export function requestError(error: unknown, fallback: string): string {
  if (!axios.isAxiosError(error)) return fallback;
  const detail = error.response?.data?.detail;
  if (typeof detail === 'string') return detail;
  switch (error.response?.status) {
    case 401: return '请在浏览器登录窗口输入个人账号和访问码。';
    case 403: return '当前账号没有执行此操作的权限。';
    case 503: return '服务暂不可用，请联系管理员检查账号配置。';
    default: return fallback;
  }
}

apiClient.interceptors.response.use(
  response => response,
  error => {
    if (axios.isAxiosError(error)) {
      const status = error.response?.status;
      if (status === 401 && error.config?.url !== '/session') {
        window.dispatchEvent(new Event('session-expired'));
      }
      if ((status === 403 || status === 409) && error.config?.url !== '/session') {
        toast.error(requestError(error, '操作已被阻止。'), { id: 'access-denied' });
      }
    }
    return Promise.reject(error);
  }
);

export default apiClient;
