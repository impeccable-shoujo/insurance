import { lazy, Suspense, useEffect, useState } from 'react';
import { Spin } from 'antd';
import { BrowserRouter, Route, Routes, useLocation, useNavigate } from 'react-router-dom';

import { getCurrentUser, logout as logoutRequest } from './api';
import { normalizeSession } from './auth';
import { HomePage } from './HomePage';
import { NotFoundPage } from './NotFoundPage';
import { applyPath } from './routes';
import type { AuthSession } from './types';

const AdvisorPage = lazy(() =>
  import('./AdvisorPage').then((module) => ({ default: module.AdvisorPage })),
);
const ApplicationPage = lazy(() =>
  import('./ApplicationPage').then((module) => ({ default: module.ApplicationPage })),
);
const ClaimPage = lazy(() =>
  import('./ClaimPage').then((module) => ({ default: module.ClaimPage })),
);

const PAGE_TITLES: Record<string, string> = {
  '/': '安心保 · 保险智能商城',
  '/advisor': '智能顾问 · 安心保',
  '/apply': '投保流程 · 安心保',
  '/claims': '理赔服务 · 安心保',
};

function Loading() {
  return (
    <div className="app-loading">
      <Spin size="large" />
    </div>
  );
}

/** 路由与鉴权编排。抽出来是为了能在测试里用 MemoryRouter 单独挂载。 */
export function AppRoutes() {
  const [session, setSession] = useState<AuthSession | null>(null);
  const [checkingSession, setCheckingSession] = useState(true);
  const navigate = useNavigate();
  const location = useLocation();

  useEffect(() => {
    const controller = new AbortController();
    let active = true;

    getCurrentUser(controller.signal)
      .then((response) => {
        if (active) setSession(normalizeSession(response));
      })
      .catch(() => {
        if (active) setSession(null);
      })
      .finally(() => {
        if (active) setCheckingSession(false);
      });

    return () => {
      active = false;
      controller.abort();
    };
  }, []);

  useEffect(() => {
    document.title = PAGE_TITLES[location.pathname] ?? '安心保 · 保险智能商城';
    window.scrollTo({ top: 0 });
  }, [location.pathname]);

  async function logout() {
    try {
      await logoutRequest();
    } finally {
      setSession(null);
      navigate('/');
    }
  }

  function sessionExpired() {
    setSession(null);
    navigate('/');
  }

  if (checkingSession) {
    return <Loading />;
  }

  const homePage = (initialAuthOpen = false, initialClaimOpen = false) => (
    <HomePage
      session={session}
      initialAuthOpen={initialAuthOpen}
      initialClaimOpen={initialClaimOpen}
      onAuthenticated={setSession}
      onLogout={() => void logout()}
      onConsult={() => navigate('/advisor')}
      onClaim={() => navigate('/claims')}
    />
  );

  return (
    <Suspense fallback={<Loading />}>
      <Routes>
        <Route path="/" element={homePage()} />
        <Route
          path="/advisor"
          element={
            session ? (
              <AdvisorPage
                session={session}
                onBack={() => navigate('/')}
                onSessionExpired={sessionExpired}
                onApplyProduct={(target) => navigate(applyPath(target))}
                onClaim={() => navigate('/claims')}
              />
            ) : (
              homePage(true)
            )
          }
        />
        <Route
          path="/apply"
          element={
            session ? (
              <ApplicationPage
                session={session}
                onBack={() => navigate('/advisor')}
                onSessionExpired={sessionExpired}
                onClaim={() => navigate('/claims')}
              />
            ) : (
              homePage(true)
            )
          }
        />
        <Route
          path="/claims"
          element={
            session ? (
              <ClaimPage
                session={session}
                onBack={() => navigate('/')}
                onSessionExpired={sessionExpired}
              />
            ) : (
              homePage(true, true)
            )
          }
        />
        <Route path="*" element={<NotFoundPage />} />
      </Routes>
    </Suspense>
  );
}

export default function App() {
  return (
    <BrowserRouter>
      <AppRoutes />
    </BrowserRouter>
  );
}