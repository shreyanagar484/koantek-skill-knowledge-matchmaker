import { useState, type FormEvent } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { api } from "../api";
import { ErrorBanner, Loading, StatusPill, formatDate } from "../components/common";
import { SkillMultiSelect } from "../components/SkillMultiSelect";
import { useApp } from "../context";
import { errorMessage, useAsync } from "../hooks";
import type { Project } from "../types";

export default function ProjectDetailPage() {
  const { id = "" } = useParams();
  const { me, skills, reload: reloadMe } = useApp();
  const navigate = useNavigate();
  const { data: project, setData, error, loading, reload } = useAsync(() => api.project(id), [id]);
  const [actionError, setActionError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function run(fn: () => Promise<Project | void>) {
    setBusy(true);
    setActionError(null);
    try {
      const result = await fn();
      if (result) setData(result);
    } catch (e) {
      setActionError(errorMessage(e));
    } finally {
      setBusy(false);
    }
  }

  if (loading && !project) return <Loading />;
  if (error) return <ErrorBanner message={error} onRetry={() => void reload()} />;
  if (!project) return null;
  const canEdit = project.is_member;
  const isCreator = project.created_by === me?.id;

  return (
    <section>
      <p><Link to="/projects">← All projects</Link></p>
      <div className="page-head row">
        <div>
          <h1>{project.name} <StatusPill status={project.status} /></h1>
          <p className="muted">
            {project.client_name}{project.industry ? ` · ${project.industry}` : ""} · {formatDate(project.start_date)} – {project.end_date ? formatDate(project.end_date) : "ongoing"}
          </p>
        </div>
        {canEdit && (
          <div className="actions">
            <button className="btn" disabled={busy}
              onClick={() => run(() => api.updateProject(project.id, { status: project.status === "active" ? "completed" : "active" }))}>
              Mark {project.status === "active" ? "completed" : "active"}
            </button>
            {isCreator && (
              <button className="btn btn-danger" disabled={busy}
                onClick={() => {
                  if (!window.confirm(`Delete "${project.name}"? This cannot be undone.`)) return;
                  void run(async () => { await api.deleteProject(project.id); await reloadMe(); navigate("/projects"); });
                }}>
                Delete
              </button>
            )}
          </div>
        )}
      </div>
      <ErrorBanner message={actionError} />
      {project.description && <p className="card pre">{project.description}</p>}

      <div className="two-col">
        <div className="card">
          <h2>Team</h2>
          <ul className="plain-list">
            {project.members.map((m) => (
              <li key={m.consultant.id} className="row-between">
                <span>
                  <Link to={`/people/${m.consultant.id}`}>{m.consultant.display_name}</Link>
                  <span className="muted small">{m.role ? ` · ${m.role}` : ""}{m.consultant.timezone ? ` · ${m.consultant.timezone}` : ""}</span>
                </span>
                {canEdit && m.consultant.id !== project.created_by && (
                  <button className="btn btn-small" disabled={busy} onClick={() => run(async () => {
                    const updated = await api.removeMember(project.id, m.consultant.id);
                    if (m.consultant.id === me?.id) await reloadMe();
                    return updated;
                  })}>
                    Remove
                  </button>
                )}
              </li>
            ))}
          </ul>
          {canEdit && <AddMember project={project} onAdded={setData} />}
        </div>
        <div className="card">
          <h2>Tech stack</h2>
          {canEdit ? (
            <SkillMultiSelect skills={skills} selected={project.skills.map((s) => s.id)} max={50}
              onChange={(ids) => run(() => api.setProjectSkills(project.id, ids))} />
          ) : (
            <div className="chips">{project.skills.map((s) => <span className="chip chip-static" key={s.id}>{s.name}</span>)}</div>
          )}
          {!canEdit && <p className="small muted">Only project members can edit this project.</p>}
        </div>
      </div>
    </section>
  );
}

function AddMember({ project, onAdded }: { project: Project; onAdded: (p: Project) => void }) {
  const { data: people } = useAsync(() => api.consultants(), []);
  const [consultantId, setConsultantId] = useState("");
  const [role, setRole] = useState("");
  const [error, setError] = useState<string | null>(null);
  const memberIds = new Set(project.members.map((m) => m.consultant.id));

  async function submit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    try {
      onAdded(await api.addMember(project.id, consultantId, role || null));
      setConsultantId("");
      setRole("");
    } catch (err) {
      setError(errorMessage(err));
    }
  }

  return (
    <form className="form inline-form" onSubmit={submit}>
      <ErrorBanner message={error} />
      <select required value={consultantId} onChange={(e) => setConsultantId(e.target.value)} aria-label="Consultant to add">
        <option value="">Add a colleague…</option>
        {people?.filter((p) => !memberIds.has(p.id)).map((p) => <option key={p.id} value={p.id}>{p.display_name} ({p.email})</option>)}
      </select>
      <input maxLength={80} value={role} onChange={(e) => setRole(e.target.value)} placeholder="Role" aria-label="Role" />
      <button className="btn">Add</button>
    </form>
  );
}
