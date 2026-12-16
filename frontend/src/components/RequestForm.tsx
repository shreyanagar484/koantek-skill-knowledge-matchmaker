import { useState, type FormEvent } from "react";
import { api } from "../api";
import { errorMessage } from "../hooks";
import type { ConsultantSummary, Membership, RequestType, SkillRef } from "../types";
import { ErrorBanner, Modal } from "./common";

interface Props {
  recipient: ConsultantSummary;
  skills: SkillRef[]; // skills to offer as the topic area (usually the recipient's matched skills)
  myProjects: Membership[];
  defaultSkillId?: string;
  onClose: () => void;
  onSent: () => void;
}

export function RequestForm({ recipient, skills, myProjects, defaultSkillId, onClose, onSent }: Props) {
  const [type, setType] = useState<RequestType>("session");
  const [skillId, setSkillId] = useState(defaultSkillId ?? "");
  const [projectId, setProjectId] = useState("");
  const [topic, setTopic] = useState("");
  const [message, setMessage] = useState("");
  const [timeframe, setTimeframe] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  async function submit(e: FormEvent) {
    e.preventDefault();
    setSaving(true);
    setError(null);
    try {
      await api.createRequest({
        recipient_id: recipient.id,
        request_type: type,
        topic,
        message,
        skill_id: skillId || null,
        project_id: projectId || null,
        preferred_timeframe: timeframe || null,
      });
      onSent();
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setSaving(false);
    }
  }

  return (
    <Modal title={`Ask ${recipient.display_name}`} onClose={onClose}>
      <form onSubmit={submit} className="form">
        <ErrorBanner message={error} />
        <fieldset className="segmented">
          <legend>What do you need?</legend>
          <label className={type === "session" ? "active" : ""}>
            <input type="radio" name="type" checked={type === "session"} onChange={() => setType("session")} />
            Knowledge-sharing session
          </label>
          <label className={type === "review" ? "active" : ""}>
            <input type="radio" name="type" checked={type === "review"} onChange={() => setType("review")} />
            Technical review
          </label>
        </fieldset>
        <label>
          Topic
          <input required minLength={3} maxLength={200} value={topic} onChange={(e) => setTopic(e.target.value)}
            placeholder="e.g. Review my Delta Live Tables pipeline design" />
        </label>
        <div className="grid-2">
          <label>
            Skill area
            <select value={skillId} onChange={(e) => setSkillId(e.target.value)}>
              <option value="">—</option>
              {skills.map((s) => (
                <option key={s.id} value={s.id}>{s.name}</option>
              ))}
            </select>
          </label>
          <label>
            Related project (yours)
            <select value={projectId} onChange={(e) => setProjectId(e.target.value)}>
              <option value="">—</option>
              {myProjects.map((p) => (
                <option key={p.project_id} value={p.project_id}>{p.project_name}</option>
              ))}
            </select>
          </label>
        </div>
        <label>
          Message
          <textarea required maxLength={4000} rows={5} value={message} onChange={(e) => setMessage(e.target.value)}
            placeholder="Context, what you've tried, links to code or docs…" />
        </label>
        <label>
          Preferred timeframe <span className="muted">(optional)</span>
          <input maxLength={120} value={timeframe} onChange={(e) => setTimeframe(e.target.value)}
            placeholder={`e.g. Async this week · their timezone: ${recipient.timezone ?? "unknown"}`} />
        </label>
        <div className="actions">
          <button type="button" className="btn" onClick={onClose}>Cancel</button>
          <button type="submit" className="btn btn-primary" disabled={saving}>{saving ? "Sending…" : "Send request"}</button>
        </div>
      </form>
    </Modal>
  );
}
