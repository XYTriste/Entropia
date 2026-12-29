import { Routes, Route, Navigate, Link } from 'react-router-dom';
import Layout from '@/components/Layout';
import DashboardView from '@/pages/DashboardView';
import BaseDataView from '@/pages/BaseDataView';
import SchedulerView from '@/pages/SchedulerView';
import ResultsView from '@/pages/ResultsView';
import { useAccess } from '@/components/SessionGate';
import ImportExportView from '@/pages/ImportExportView';
import AuditLogsView from '@/pages/AuditLogsView';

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
