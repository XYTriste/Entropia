import { lazy } from 'react';
import { Routes, Route, Navigate, Link } from 'react-router-dom';
import Layout from '@/components/Layout';
import { useAccess } from '@/components/SessionGate';

const DashboardView = lazy(() => import('@/pages/DashboardView'));
const BaseDataView = lazy(() => import('@/pages/BaseDataView'));
const SchedulerView = lazy(() => import('@/pages/SchedulerView'));
const ResultsView = lazy(() => import('@/pages/ResultsView'));
const ImportExportView = lazy(() => import('@/pages/ImportExportView'));
const AuditLogsView = lazy(() => import('@/pages/AuditLogsView'));

function ReadOnly({ message }: { message: string }) {
  return (
    <div className="page-container px-6">
      <section className="glass-card max-w-xl mx-auto rounded-3xl p-6 space-y-4">
        <h1 className="text-lg font-medium">只读模式</h1>
        <p>{message}</p>
        <Link className="inline-block underline" to="/results">查看排考结果</Link>
      </section>
    </div>
  );
}

function App() {
  const { isAdmin, canWrite } = useAccess();
  const restricted = <ReadOnly message="当前账号没有访问此功能的权限。" />;
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route path="/" element={<Navigate to="/dashboard" replace />} />
        <Route path="/dashboard" element={<DashboardView />} />
        <Route path="/base-data" element={<BaseDataView />} />
        <Route path="/scheduler" element={canWrite ? <SchedulerView /> : restricted} />
        <Route path="/results" element={<ResultsView />} />
        <Route path="/adjustments" element={isAdmin ? <Navigate to="/results?edit=adjust" replace /> : restricted} />
        <Route path="/transfer" element={isAdmin ? <Navigate to="/results?edit=transfer" replace /> : restricted} />
        <Route path="/import-export" element={<ImportExportView />} />
        <Route path="/audit-logs" element={isAdmin ? <AuditLogsView /> : restricted} />
      </Route>
    </Routes>
  );
}

export default App;
