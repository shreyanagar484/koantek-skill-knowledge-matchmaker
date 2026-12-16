import { useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { api } from "../api";
import { Empty, ErrorBanner, Loading, ProficiencyMeter } from "../components/common";
import { RequestForm } from "../components/RequestForm";
import { SkillMultiSelect } from "../components/SkillMultiSelect";
import { useApp } from "../context";
import { errorMessage } from "../hooks";
import { PROFICIENCY_LABELS, type DiscoveryResult } from "../types";

export default function DiscoverPage() {
  const { me, skills, reloadCounts } = useApp();
  const [selected, setSelected] = useState<string[]>([]);
  const [minProf, setMinProf] = useState(1);
  const [matchAll, setMatchAll] = useState(false);
  const [timezone, setTimezone] = useState("");
  const [results, setResults] = useState<DiscoveryResult[] | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [asking, setAsking] = useState<DiscoveryResult | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  async function search(e?: FormEvent) {
    e?.preventDefault();
    if (selected.length === 0) {
      setError("Pick at least one skill you need help with.");
      return;
    }
    setLoading(true);
    setError(null);
    setNotice(null);
    try {
      setResults(await api.discover({ skill_ids: selected, min_proficiency: minProf, match_all: matchAll, timezone: timezone || undefined }));
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setLoading(false);
    }
  }

  return (
    <section>
      <div className="page-head">
        <h1>Discover expertise</h1>
        <p className="muted">Find consultants on other engagements who know what you need, then ask for a session or a review.</p>
      </div>

      <form className="card filters" onSubmit={search}>
        <label className="grow">
          Skills you need
          <SkillMultiSelect skills={skills} selected={selected} onChange={setSelected} placeholder="e.g. Unity Catalog, MLflow…" />
        </label>
        <label>
          Minimum level
          <select value={minProf} onChange={(e) => setMinProf(Number(e.target.value))}>
            {[1, 2, 3, 4, 5].map((p) => (
              <option key={p} value={p}>{p} · {PROFICIENCY_LABELS[p]}</option>
            ))}
          </select>
        </label>
        <label>
          Same timezone as
          <select value={timezone} onChange={(e) => setTimezone(e.target.value)}>
            <option value="">Any timezone</option>
            {me?.timezone && <option value={me.timezone}>Mine ({me.timezone})</option>}
          </select>
        </label>
        <label className="checkbox">
          <input type="checkbox" checked={matchAll} onChange={(e) => setMatchAll(e.target.checked)} />
          Must have all skills
        </label>
        <button className="btn btn-primary" type="submit" disabled={loading}>Search</button>
      </form>

      <ErrorBanner message={error} />
      {notice && <div className="banner banner-ok">{notice}</div>}
      {loading && <Loading label="Searching…" />}

      {results && !loading && results.length === 0 && (
        <Empty>No one matches yet. Try a lower minimum level, fewer skills, or invite colleagues to fill in their profiles.</Empty>
      )}

      <div className="results">
        {results?.map((r) => (
          <article className="card result" key={r.consultant.id}>
            <header className="card-head">
              <div>
                <h3><Link to={`/people/${r.consultant.id}`}>{r.consultant.display_name}</Link></h3>
                <p className="muted small">
                  {[r.consultant.title, r.consultant.region, r.consultant.timezone].filter(Boolean).join(" · ") || "Profile not filled in"}
                </p>
              </div>
              <div className="score" title="Match score: proficiency, experience and project use">
                <strong>{r.score}</strong>
                <span className="small muted">{r.matched_count}/{r.requested_count} skills</span>
              </div>
            </header>
            <ul className="skill-list">
              {r.matched_skills.map((s) => (
                <li key={s.skill_id}>
                  <span className="skill-name">{s.name}</span>
                  <ProficiencyMeter value={s.proficiency} />
                  <span className="muted small">
                    {s.proficiency_label}{s.years_experience ? ` · ${s.years_experience} yrs` : ""}
                    {s.used_on_projects.length > 0 && ` · used on ${s.used_on_projects.join(", ")}`}
                  </span>
                </li>
              ))}
            </ul>
            {r.active_projects.length > 0 && <p className="small muted">Currently on: {r.active_projects.join(", ")}</p>}
            <div className="actions">
              <button className="btn btn-primary" onClick={() => setAsking(r)}>Request help</button>
            </div>
          </article>
        ))}
      </div>

      {asking && me && (
        <RequestForm
          recipient={asking.consultant}
          skills={asking.matched_skills.map((s) => ({ id: s.skill_id, name: s.name, category: "" }))}
          defaultSkillId={asking.matched_skills[0]?.skill_id}
          myProjects={me.projects}
          onClose={() => setAsking(null)}
          onSent={() => {
            setNotice(`Request sent to ${asking.consultant.display_name}. Track it under Requests.`);
            setAsking(null);
            void reloadCounts();
          }}
        />
      )}
    </section>
  );
}
