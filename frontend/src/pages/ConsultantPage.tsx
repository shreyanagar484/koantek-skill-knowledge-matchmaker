import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api } from "../api";
import { Empty, ErrorBanner, Loading, ProficiencyMeter, StatusPill } from "../components/common";
import { RequestForm } from "../components/RequestForm";
import { useApp } from "../context";
import { useAsync } from "../hooks";
import { PROFICIENCY_LABELS } from "../types";

export default function ConsultantPage() {
  const { id = "" } = useParams();
  const { me, reloadCounts } = useApp();
  const { data: c, error, loading, reload } = useAsync(() => api.consultant(id), [id]);
  const [asking, setAsking] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);

  if (loading && !c) return <Loading />;
  if (error) return <ErrorBanner message={error} onRetry={() => void reload()} />;
  if (!c) return null;
  const isMe = c.id === me?.id;

  return (
    <section>
      <p><Link to="/people">← People</Link></p>
      <div className="page-head row">
        <div>
          <h1>{c.display_name}</h1>
          <p className="muted">{[c.title, c.region, c.timezone].filter(Boolean).join(" · ")}</p>
          <p className="small muted">{c.email}</p>
        </div>
        {isMe ? (
          <Link className="btn" to="/profile">Edit my profile</Link>
        ) : (
          <button className="btn btn-primary" onClick={() => setAsking(true)}>Request help</button>
        )}
      </div>
      {notice && <div className="banner banner-ok">{notice}</div>}
      {c.bio && <p className="card pre">{c.bio}</p>}
      <div className="two-col">
        <div className="card">
          <h2>Skills</h2>
          {c.skills.length === 0 ? <Empty>No skills listed yet.</Empty> : (
            <ul className="skill-list">
              {c.skills.map((s) => (
                <li key={s.skill_id}>
                  <span className="skill-name">{s.name}</span>
                  <ProficiencyMeter value={s.proficiency} />
                  <span className="muted small">{PROFICIENCY_LABELS[s.proficiency]}{s.years_experience ? ` · ${s.years_experience} yrs` : ""}</span>
                </li>
              ))}
            </ul>
          )}
        </div>
        <div className="card">
          <h2>Projects</h2>
          {c.projects.length === 0 ? <Empty>Not on any registered project.</Empty> : (
            <ul className="plain-list">
              {c.projects.map((p) => (
                <li key={p.project_id}>
                  <Link to={`/projects/${p.project_id}`}>{p.project_name}</Link>
                  <span className="muted small"> · {p.client_name}{p.role ? ` · ${p.role}` : ""}</span> <StatusPill status={p.status} />
                </li>
              ))}
            </ul>
          )}
        </div>
      </div>
      {asking && me && (
        <RequestForm
          recipient={c}
          skills={c.skills.map((s) => ({ id: s.skill_id, name: s.name, category: s.category }))}
          myProjects={me.projects}
          onClose={() => setAsking(false)}
          onSent={() => {
            setAsking(false);
            setNotice("Request sent. Track it under Requests.");
            void reloadCounts();
          }}
        />
      )}
    </section>
  );
}
