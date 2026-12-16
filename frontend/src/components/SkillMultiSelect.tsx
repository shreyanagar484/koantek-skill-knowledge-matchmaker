import { useMemo, useState } from "react";
import type { Skill } from "../types";

interface Props {
  skills: Skill[];
  selected: string[];
  onChange: (ids: string[]) => void;
  placeholder?: string;
  max?: number;
}

/** Type-ahead chip picker for skills. */
export function SkillMultiSelect({ skills, selected, onChange, placeholder = "Search skills…", max = 10 }: Props) {
  const [query, setQuery] = useState("");
  const byId = useMemo(() => new Map(skills.map((s) => [s.id, s])), [skills]);
  const matches = useMemo(() => {
    const q = query.trim().toLowerCase();
    return skills
      .filter((s) => !selected.includes(s.id) && (!q || s.name.toLowerCase().includes(q) || s.category.toLowerCase().includes(q)))
      .slice(0, 8);
  }, [skills, selected, query]);

  const add = (id: string) => {
    if (selected.length >= max) return;
    onChange([...selected, id]);
    setQuery("");
  };

  return (
    <div className="multiselect">
      <div className="chips">
        {selected.map((id) => (
          <span className="chip" key={id}>
            {byId.get(id)?.name ?? "Unknown"}
            <button type="button" aria-label={`Remove ${byId.get(id)?.name}`} onClick={() => onChange(selected.filter((x) => x !== id))}>
              ×
            </button>
          </span>
        ))}
      </div>
      <input
        value={query}
        onChange={(e) => setQuery(e.target.value)}
        placeholder={selected.length >= max ? `Up to ${max} skills` : placeholder}
        disabled={selected.length >= max}
        aria-label="Search skills"
        onKeyDown={(e) => {
          if (e.key === "Enter" && matches[0]) {
            e.preventDefault();
            add(matches[0].id);
          }
        }}
      />
      {query && (
        <ul className="suggestions" role="listbox">
          {matches.length === 0 && <li className="muted">No matching skills</li>}
          {matches.map((s) => (
            <li key={s.id}>
              <button type="button" onClick={() => add(s.id)}>
                {s.name} <span className="muted">· {s.category}</span>
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
