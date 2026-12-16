import { useState } from "react";
import { NavLink, Navigate, Route, Routes } from "react-router-dom";
import { DEV_USER_KEY } from "./api";
import { ErrorBanner, Loading } from "./components/common";
import { useApp } from "./context";
import ConsultantPage from "./pages/ConsultantPage";
import DiscoverPage from "./pages/DiscoverPage";
import PeoplePage from "./pages/PeoplePage";
import ProfilePage from "./pages/ProfilePage";
import ProjectDetailPage from "./pages/ProjectDetailPage";
import ProjectsPage from "./pages/ProjectsPage";
import RequestsPage from "./pages/RequestsPage";

export default function App() {
  const { me, counts, error, reload } = useApp();
  const [menuOpen, setMenuOpen] = useState(false);
  const pending = counts?.inbox_pending ?? 0;

  return (
    <div className="shell">
      <header className="topbar">
        <div className="brand">
          <span className="logo" aria-hidden>◆</span>
          <span>
            <strong>Skill &amp; Knowledge Matchmaker</strong>
            <span className="brand-sub">Koantek</span>
          </span>
        </div>
        <button className="btn-icon menu-toggle" aria-label="Menu" onClick={() => setMenuOpen((o) => !o)}>☰</button>
        <nav className={menuOpen ? "nav open" : "nav"} onClick={() => setMenuOpen(false)}>
          <NavLink to="/discover">Discover</NavLink>
          <NavLink to="/requests">
            Requests {pending > 0 && <span className="badge" aria-label={`${pending} pending`}>{pending}</span>}
          </NavLink>
          <NavLink to="/projects">Projects</NavLink>
          <NavLink to="/people">People</NavLink>
          <NavLink to="/profile">My profile</NavLink>
        </nav>
        {me && <span className="whoami" title={me.email}>{me.display_name}</span>}
      </header>
      {import.meta.env.DEV && <DevUserSwitcher />}
      <main className="content">
        <ErrorBanner message={error} onRetry={() => void reload()} />
        {!me && !error && <Loading label="Signing you in…" />}
        {me && (
          <Routes>
            <Route path="/" element={<Navigate to={me.skills.length === 0 ? "/profile" : "/discover"} replace />} />
            <Route path="/discover" element={<DiscoverPage />} />
            <Route path="/requests" element={<RequestsPage />} />
            <Route path="/projects" element={<ProjectsPage />} />
            <Route path="/projects/:id" element={<ProjectDetailPage />} />
            <Route path="/people" element={<PeoplePage />} />
            <Route path="/people/:id" element={<ConsultantPage />} />
            <Route path="/profile" element={<ProfilePage />} />
            <Route path="*" element={<p>Page not found.</p>} />
          </Routes>
        )}
      </main>
    </div>
  );
}

/** Local development only: switch between test identities (production identity comes from Databricks SSO). */
function DevUserSwitcher() {
  const [value, setValue] = useState(() => {
    try {
      return window.localStorage.getItem(DEV_USER_KEY) ?? "";
    } catch {
      return "";
    }
  });
  return (
    <div className="devbar">
      <span>DEV · act as</span>
      <input value={value} onChange={(e) => setValue(e.target.value)} placeholder="(DEV_USER_EMAIL default)" />
      <button
        className="btn btn-small"
        onClick={() => {
          try {
            if (value) window.localStorage.setItem(DEV_USER_KEY, value);
            else window.localStorage.removeItem(DEV_USER_KEY);
          } catch {
            /* ignore */
          }
          window.location.reload();
        }}
      >
        Switch
      </button>
    </div>
  );
}
