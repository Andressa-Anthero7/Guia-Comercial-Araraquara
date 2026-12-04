import {StrictMode, Suspense} from 'react';
import {useEffect, useState} from 'react';
import {createRoot} from 'react-dom/client';
import App from './App.tsx';
import { CookieConsent } from './components/CookieConsent';
import './index.css';

function Root() {
  const [pathname, setPathname] = useState(() => window.location.pathname);

  useEffect(() => {
    const syncPath = () => setPathname(window.location.pathname);
    const syncAfterManagementNavigation = () => window.setTimeout(syncPath, 0);
    window.addEventListener('popstate', syncPath);
    window.addEventListener('gca:route-change', syncPath);
    window.addEventListener('management-navigate', syncAfterManagementNavigation);
    return () => {
      window.removeEventListener('popstate', syncPath);
      window.removeEventListener('gca:route-change', syncPath);
      window.removeEventListener('management-navigate', syncAfterManagementNavigation);
    };
  }, []);

  const isBackoffice = /^\/backoffice(?:\/|$)/.test(pathname);
  return <><App />{!isBackoffice && <CookieConsent />}</>;
}

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <Suspense fallback={<div role="status" className="flex min-h-screen items-center justify-center text-stone-600">Carregando...</div>}><Root /></Suspense>
  </StrictMode>,
);
