import { useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api";
import { errorMessage } from "../hooks";
import type { KnowledgeRequest, RequestAction } from "../types";
import { ErrorBanner, StatusPill, formatDate } from "./common";

const ACTION_LABELS: Record<RequestAction, string> = {
  accepted: "Accept",
  declined: "Decline",
  completed: "Mark completed",
  cancelled: "Cancel request",
};

interface Props {
  request: KnowledgeRequest;
  onChanged: (updated: KnowledgeRequest) => void;
  updateFn?: typeof api.updateRequest; // injectable for tests
}

/** One knowledge request with the actions the backend says the current user may take. */
export function RequestCard({ request: r, onChanged, updateFn = api.updateRequest }: Props) {
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const other = r.my_role === "requester" ? r.recipient : r.requester;

  async function act(action: RequestAction) {
    setBusy(true);
    setError(null);
    try {
      onChanged(await updateFn(r.id, action, note));
      setNote("");
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setBusy(false);
    }
  }

  return (
    <article className="card request-card">
      <header className="card-head">
        <div>
          <span className="tag">{r.request_type === "review" ? "Technical review" : "Knowledge session"}</span>
          <h3>{r.topic}</h3>
          <p className="muted small">
            {r.my_role === "requester" ? "To " : "From "}
            <Link to={`/people/${other.id}`}>{other.display_name}</Link>
            {other.timezone && ` · ${other.timezone}`} · {formatDate(r.created_at)}
          </p>
        </div>
        <StatusPill status={r.status} />
      </header>
      <p className="pre">{r.message}</p>
      <dl className="meta">
        {r.skill && (<><dt>Skill</dt><dd>{r.skill.name}</dd></>)}
        {r.project && (<><dt>Project</dt><dd><Link to={`/projects/${r.project.id}`}>{r.project.name}</Link></dd></>)}
        {r.preferred_timeframe && (<><dt>When</dt><dd>{r.preferred_timeframe}</dd></>)}
        {r.response_note && (<><dt>Note</dt><dd className="pre">{r.response_note}</dd></>)}
      </dl>
      <ErrorBanner message={error} />
      {r.allowed_actions.length > 0 && (
        <div className="request-actions">
          <input value={note} onChange={(e) => setNote(e.target.value)} maxLength={2000}
            placeholder="Optional note (e.g. proposed time, link)" aria-label="Response note" />
          {r.allowed_actions.map((a) => (
            <button key={a} disabled={busy} className={`btn btn-small ${a === "accepted" || a === "completed" ? "btn-primary" : ""}`} onClick={() => act(a)}>
              {ACTION_LABELS[a]}
            </button>
          ))}
        </div>
      )}
    </article>
  );
}
