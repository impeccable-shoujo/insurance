import { lazy, Suspense, useEffect, useState } from 'react';
import { Spin } from 'antd';

import { getCurrentUser, logout as logoutRequest } from './api';
import { normalizeSession } from './auth';
import { HomePage } from './HomePage';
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

function navigate(path: string) {
  window.history.pushState({}, '', path);
  window.dispatchEvent(new PopStateEvent('popstate'));
}

function applyPath(target: { productId: string; planId: string; itemId: string }) {
  const params = new URLSearchParams({
    product_id: target.productId,
    plan_id: target.planId,
    item_id: target.itemId,
  });
  return `/apply?${params.toString()}`;
}

export default function App() {
  const [path, setPath] = useState(window.location.pathname);
  const [session, setSession] = useState<AuthSession | null>(null);
  const [checkingSession, setCheckingSession] = useState(true);

  useEffect(() => {
    const updatePath = () => setPath(window.location.pathname);
    window.addEventListener('popstate', updatePath);

    let active = true;
    const controller = new AbortController();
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
      window.removeEventListener('popstate', updatePath);
    };
  }, []);

  function authenticated(nextSession: AuthSession) {
    setSession(nextSession);
  }

  async function logout() {
    try {
      await logoutRequest();
    } finally {
      setSession(null);
      if (path === '/advisor' || path === '/apply' || path === '/claims') navigate('/');
    }
  }

  function sessionExpired() {
    setSession(null);
    navigate('/');
  }

  if (checkingSession) {
    return (
      <div className="app-loading">
        <Spin size="large" />
      </div>
    );
  }

  let page;
  if (path === '/advisor' && session) {
    page = (
      <AdvisorPage
        session={session}
        onBack={() => navigate('/')}
        onSessionExpired={sessionExpired}
        onApplyProduct={(target) => navigate(applyPath(target))}
        onClaim={() => navigate('/claims')}
      />
    );
  } else if (path === '/apply' && session) {
    page = (
      <ApplicationPage
        session={session}
        onBack={() => navigate('/advisor')}
        onSessionExpired={sessionExpired}
        onClaim={() => navigate('/claims')}
      />
    );
  } else if (path === '/claims' && session) {
    page = (
      <ClaimPage
        session={session}
        onBack={() => navigate('/')}
        onSessionExpired={sessionExpired}
      />
    );
  } else {
    page = (
      <HomePage
        session={session}
        initialAuthOpen={path === '/advisor' || path === '/apply' || path === '/claims'}
        initialClaimOpen={path === '/claims'}
        onAuthenticated={authenticated}
        onLogout={() => void logout()}
        onConsult={() => navigate('/advisor')}
        onClaim={() => navigate('/claims')}
      />
    );
  }

  return (
    <Suspense
      fallback={
        <div className="app-loading">
          <Spin size="large" />
        </div>
      }
    >
      {page}
    </Suspense>
  );
}
