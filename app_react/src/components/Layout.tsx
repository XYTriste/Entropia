import { Component, Suspense, type ReactNode } from 'react';
import { Outlet, useLocation } from 'react-router-dom';
import Header from './Header';
import Footer from './Footer';

class PageBoundary extends Component<{ children: ReactNode }> {
  state = { failed: false };
  static getDerivedStateFromError() { return { failed: true }; }

  render() {
    if (!this.state.failed) return this.props.children;
    return (
      <div className="page-container p-6 space-y-3" role="alert">
        <p>页面加载失败。请检查网络连接，或刷新页面获取最新版本。</p>
        <button className="underline" onClick={() => window.location.reload()}>刷新页面</button>
      </div>
    );
  }
}

export default function Layout() {
  const { pathname } = useLocation();
  return (
    <div className="min-h-screen flex flex-col bg-[var(--page-bg)] transition-colors duration-300">
      <Header />
      <main className="flex-1 relative">
        <PageBoundary key={pathname}>
          <Suspense fallback={<p role="status" className="page-container p-6">正在加载页面…</p>}>
            <Outlet />
          </Suspense>
        </PageBoundary>
      </main>
      <Footer />
    </div>
  );
}
