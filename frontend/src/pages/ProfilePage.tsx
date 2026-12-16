import { useMemo, useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { api } from "../api";
import { Empty, ErrorBanner, ProficiencyMeter, StatusPill } from "../components/common";
import { useApp } from "../context";
import { errorMessage } from "../hooks";
import { PROFICIENCY_LABELS } from "../types";

const TIMEZONES: string[] = (() => {
  const intl = Intl as unknown as { supportedValuesOf?: (k: string) => string[] };
  try {
    return intl.supportedValuesOf ? intl.supportedValuesOf("timeZone") : [];
  } catch {
    return [];
  }
})();

export default function ProfilePage() {
  const { me } = useApp();
  if (!me) return null;
  return (
    <section>
      <div className="page-head">
        <h1>My profile</h1>
        <p className="muted">Tell other islands who you are, where you are, and what you know.</p>
      </div>
      {me.skills.length === 0 && (
        <div className="banner banner-info">Welcome! Add a few skills below so colleagues can find you.</div>
      )}
      <div className="two-col">
        <ProfileForm key={me.id} />
        <SkillsEditor />
      </div>
      <div className="card">
        <h2>My projects</h2>
        {me.projects.length === 0 ? (
          <Empty>
            You're not on any project yet. <Link to="/projects">Register your current engagement</Link>.
          </Empty>
        ) : (
          <ul className="plain-list">
            {me.projects.map((p) => (
              <li key={p.project_id}>
                <Link to={`/projects/${p.project_id}`}>{p.project_name}</Link>
                <span className="muted"> · {p.client_name}{p.role ? ` · ${p.role}` : ""}</span> <StatusPill status={p.status} />
              </li>
            ))}
          </ul>
        )}
      </div>
    </section>
  );
}

function ProfileForm() {
    const { me, setMe } = useApp();
    const [form, setForm] = useState({
      display_name: me!.display_name,
      title: me!.title ?? "",
      timezone: me!.timezone ?? "",
      region: me!.region ?? "",
      bio: me!.bio ?? "",
    });
    const [error, setError] = useState<string | null>(null);
    const [saved, setSaved] = useState(false);
    const [saving, setSaving] = useState(false);
    const set = (k: keyof typeof form) => (e: { target: { value: string } }) => {
      setSaved(false);
      setForm({ ...form, [k]: e.target.value });
    };

    async function save(e: FormEvent) {
      e.preventDefault();
      setSaving(true);
      setError(null);
      try {
        setMe(await api.updateMe({
          display_name: form.display_name,
          title: form.title || null,
          timezone: form.timezone || null,
          region: form.region || null,
          bio: form.bio || null,
        }));
        setSaved(true);
      } catch (err) {
        setError(errorMessage(err));
      } finally {
        setSaving(false);
      }
    }

    return (
      <form className="card form" onSubmit={save}>
        <h2>About me</h2>
        <ErrorBanner message={error} />
        <label>Name<input required maxLength={120} value={form.display_name} onChange={set("display_name")} /></label>
        <label>Email<input value={me!.email} disabled /></label>
        <label>Title<input maxLength={120} value={form.title} onChange={set("title")} placeholder="e.g. Senior Data Engineer" /></label>
        <div className="grid-2">
          <label>
            Timezone
            <input list="tz-list" maxLength={64} value={form.timezone} onChange={set("timezone")} placeholder="e.g. Asia/Kolkata" />
            <datalist id="tz-list">{TIMEZONES.map((tz) => <option key={tz} value={tz} />)}</datalist>
          </label>
          <label>Region<input maxLength={64} value={form.region} onChange={set("region")} placeholder="e.g. India" /></label>
        </div>
        <label>Bio<textarea rows={4} maxLength={2000} value={form.bio} onChange={set("bio")} placeholder="Specialities, certifications, what you love helping with…" /></label>
        <div className="actions">
          {saved && <span className="ok small">Saved ✓</span>}
          <button className="btn btn-primary" disabled={saving}>{saving ? "Saving…" : "Save profile"}</button>
        </div>
      </form>
    );
  }

function SkillsEditor() {
    const { me, setMe, skills, reloadSkills } = useApp();
    const [skillId, setSkillId] = useState("");
    const [newName, setNewName] = useState("");
    const [newCategory, setNewCategory] = useState("");
    const [prof, setProf] = useState(3);
    const [years, setYears] = useState(1);
    const [error, setError] = useState<string | null>(null);
    const [busy, setBusy] = useState(false);
    const mine = new Set(me!.skills.map((s) => s.skill_id));
    const available = useMemo(() => skills.filter((s) => !mine.has(s.id)), [skills, me]); // eslint-disable-line react-hooks/exhaustive-deps
    const categories = useMemo(() => [...new Set(skills.map((s) => s.category))].sort(), [skills]);

    async function run(fn: () => Promise<void>) {
      setBusy(true);
      setError(null);
      try {
        await fn();
      } catch (err) {
        setError(errorMessage(err));
      } finally {
        setBusy(false);
      }
    }

    async function add(e: FormEvent) {
      e.preventDefault();
      await run(async () => {
        let id = skillId;
        if (skillId === "__new__") {
          const created = await api.createSkill(newName, newCategory || "Other");
          await reloadSkills();
          id = created.id;
        }
        if (!id) throw new Error("Choose a skill");
        setMe(await api.setMySkill(id, prof, years));
        setSkillId("");
        setNewName("");
      });
    }

    return (
      <div className="card">
        <h2>My skills</h2>
        <ErrorBanner message={error} />
        {me!.skills.length === 0 ? (
          <Empty>No skills yet.</Empty>
        ) : (
          <table className="table">
            <thead><tr><th>Skill</th><th>Level</th><th>Years</th><th /></tr></thead>
            <tbody>
              {me!.skills.map((s) => (
                <tr key={s.skill_id}>
                  <td>{s.name}<div className="muted small">{s.category}</div></td>
                  <td>
                    <select aria-label={`Level for ${s.name}`} value={s.proficiency} disabled={busy}
                      onChange={(e) => run(async () => setMe(await api.setMySkill(s.skill_id, Number(e.target.value), s.years_experience)))}>
                      {[1, 2, 3, 4, 5].map((p) => <option key={p} value={p}>{p} · {PROFICIENCY_LABELS[p]}</option>)}
                    </select>
                    <ProficiencyMeter value={s.proficiency} />
                  </td>
                  <td>{s.years_experience}</td>
                  <td>
                    <button className="btn btn-small btn-danger" disabled={busy}
                      onClick={() => run(async () => { await api.removeMySkill(s.skill_id); setMe(await api.me()); })}>
                      Remove
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
        <form className="form add-skill" onSubmit={add}>
          <h3>Add a skill</h3>
          <label>
            Skill
            <select required value={skillId} onChange={(e) => setSkillId(e.target.value)}>
              <option value="">Choose…</option>
              {categories.map((cat) => (
                <optgroup key={cat} label={cat}>
                  {available.filter((s) => s.category === cat).map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
                </optgroup>
              ))}
              <option value="__new__">+ Not listed – add a new skill</option>
            </select>
          </label>
          {skillId === "__new__" && (
            <div className="grid-2">
              <label>New skill name<input required maxLength={80} value={newName} onChange={(e) => setNewName(e.target.value)} /></label>
              <label>
                Category
                <input list="cat-list" maxLength={60} value={newCategory} onChange={(e) => setNewCategory(e.target.value)} placeholder="Other" />
                <datalist id="cat-list">{categories.map((c) => <option key={c} value={c} />)}</datalist>
              </label>
            </div>
          )}
          <div className="grid-2">
            <label>
              Level
              <select value={prof} onChange={(e) => setProf(Number(e.target.value))}>
                {[1, 2, 3, 4, 5].map((p) => <option key={p} value={p}>{p} · {PROFICIENCY_LABELS[p]}</option>)}
              </select>
            </label>
            <label>Years of experience<input type="number" min={0} max={50} value={years} onChange={(e) => setYears(Number(e.target.value))} /></label>
          </div>
          <div className="actions"><button className="btn btn-primary" disabled={busy}>Add skill</button></div>
        </form>
      </div>
    );
  }
