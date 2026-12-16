import { useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api";
import { Empty, ErrorBanner, Loading } from "../components/common";
import { useAsync } from "../hooks";

export default function PeoplePage() {
  const [q, setQ] = useState("");
  const [query, setQuery] = useState("");
  const { data, error, loading, reload } = useAsync(() => api.consultants(query || undefined), [query]);

  return (
    <section>
      <div className="page-head">
        <h1>People</h1>
        <p className="muted">Everyone who has signed in to the Matchmaker.</p>
      </div>
      <form className="toolbar" onSubmit={(e) => { e.preventDefault(); setQuery(q); }}>
        <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search name, title, region…" aria-label="Search people" />
        <button className="btn">Search</button>
      </form>
      <ErrorBanner message={error} onRetry={() => void reload()} />
      {loading && <Loading />}
      {!loading && data?.length === 0 && <Empty>No one found.</Empty>}
      <div className="grid-cards">
        {data?.map((c) => (
          <Link to={`/people/${c.id}`} className="card card-link" key={c.id}>
            <h3>{c.display_name}</h3>
            <p className="muted small">{[c.title, c.region, c.timezone].filter(Boolean).join(" · ") || c.email}</p>
            <div className="chips">{c.top_skills.map((s) => <span className="chip chip-static" key={s}>{s}</span>)}</div>
            <p className="small muted">{c.active_project_count} active project{c.active_project_count === 1 ? "" : "s"}</p>
          </Link>
        ))}
      </div>
    </section>
  );
}
