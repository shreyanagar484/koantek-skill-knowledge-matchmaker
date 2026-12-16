import { useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api } from "../api";
import { Empty, ErrorBanner, Loading, Modal, StatusPill, formatDate } from "../components/common";
import { SkillMultiSelect } from "../components/SkillMultiSelect";
import { useApp } from "../context";
import { errorMessage, useAsync } from "../hooks";
import type { ProjectStatus } from "../types";

export default function ProjectsPage() {
  const [q, setQ] = useState("");
  const [query, setQuery] = useState("");
  const [status, setStatus] = useState<ProjectStatus | "">("");
  const [mine, setMine] = useState(false);
  const [creating, setCreating] = useState(false);
  const { data, error, loading, reload } = useAsync(
    () => api.projects({ q: query || undefined, status: status || undefined, mine }),
    [query, status, mine],
  );

  return (
    <section>
      <div className="page-head row">
        <div>
          <h1>Projects</h1>
          <p className="muted">Every client engagement is an island. Register yours so others can see what you're working with.</p>
        </div>
        <button className="btn btn-primary" onClick={() => setCreating(true)}>+ Register project</button>
      </div>
      <form className="toolbar" onSubmit={(e) => { e.preventDefault(); setQuery(q); }}>
        <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search name, client, industry…" aria-label="Search projects" />
        <select value={status} onChange={(e) => setStatus(e.target.value as ProjectStatus | "")} aria-label="Status">
          <option value="">All statuses</option>
          <option value="active">Active</option>
          <option value="completed">Completed</option>
        </select>
        <label className="checkbox"><input type="checkbox" checked={mine} onChange={(e) => setMine(e.target.checked)} /> Only mine</label>
        <button className="btn">Search</button>
      </form>
      <ErrorBanner message={error} onRetry={() => void reload()} />
      {loading && <Loading />}
      {!loading && data?.length === 0 && <Empty>No projects found.</Empty>}
      <div className="grid-cards">
        {data?.map((p) => (
          <Link to={`/projects/${p.id}`} className="card card-link" key={p.id}>
            <header className="card-head">
              <div>
                <h3>{p.name}</h3>
                <p className="muted small">{p.client_name}{p.industry ? ` · ${p.industry}` : ""}</p>
              </div>
              <StatusPill status={p.status} />
            </header>
            <div className="chips">{p.skills.slice(0, 6).map((s) => <span className="chip chip-static" key={s.id}>{s.name}</span>)}</div>
            <p className="small muted">
              {p.members.length} member{p.members.length === 1 ? "" : "s"} · since {formatDate(p.start_date ?? p.created_at)}
              {p.is_member && " · you're on this"}
            </p>
          </Link>
        ))}
      </div>
      {creating && <CreateProject onClose={() => setCreating(false)} />}
    </section>
  );
}

function CreateProject({ onClose }: { onClose: () => void }) {
  const { skills, reload: reloadMe } = useApp();
  const navigate = useNavigate();
  const [form, setForm] = useState({ name: "", client_name: "", industry: "", description: "", role: "", start_date: "", end_date: "" });
  const [skillIds, setSkillIds] = useState<string[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const set = (k: keyof typeof form) => (e: { target: { value: string } }) => setForm({ ...form, [k]: e.target.value });

  async function submit(e: FormEvent) {
    e.preventDefault();
    setSaving(true);
    setError(null);
    try {
      const p = await api.createProject({
        name: form.name,
        client_name: form.client_name,
        industry: form.industry || null,
        description: form.description || null,
        role: form.role || null,
        start_date: form.start_date || null,
        end_date: form.end_date || null,
        skill_ids: skillIds,
      });
      await reloadMe();
      navigate(`/projects/${p.id}`);
    } catch (err) {
      setError(errorMessage(err));
      setSaving(false);
    }
  }

  return (
    <Modal title="Register a project" onClose={onClose}>
      <form className="form" onSubmit={submit}>
        <ErrorBanner message={error} />
        <div className="grid-2">
          <label>Project name<input required maxLength={150} value={form.name} onChange={set("name")} /></label>
          <label>Client<input required maxLength={150} value={form.client_name} onChange={set("client_name")} /></label>
          <label>Industry<input maxLength={80} value={form.industry} onChange={set("industry")} placeholder="e.g. Healthcare" /></label>
          <label>Your role<input maxLength={80} value={form.role} onChange={set("role")} placeholder="e.g. Lead Data Engineer" /></label>
          <label>Start date<input type="date" value={form.start_date} onChange={set("start_date")} /></label>
          <label>End date<input type="date" min={form.start_date || undefined} value={form.end_date} onChange={set("end_date")} /></label>
        </div>
        <label>Tech stack<SkillMultiSelect skills={skills} selected={skillIds} onChange={setSkillIds} max={50} /></label>
        <label>Description<textarea rows={3} maxLength={4000} value={form.description} onChange={set("description")} placeholder="What problem are you solving? (avoid confidential client details)" /></label>
        <div className="actions">
          <button type="button" className="btn" onClick={onClose}>Cancel</button>
          <button className="btn btn-primary" disabled={saving}>{saving ? "Saving…" : "Create project"}</button>
        </div>
      </form>
    </Modal>
  );
}
