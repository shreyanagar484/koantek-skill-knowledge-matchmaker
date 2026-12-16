// Mirrors backend/app/schemas.py (the OpenAPI contract at /docs).

export type ProjectStatus = "active" | "completed";
export type RequestType = "session" | "review";
export type RequestStatus = "pending" | "accepted" | "declined" | "completed" | "cancelled";
export type RequestAction = "accepted" | "declined" | "completed" | "cancelled";

export interface Skill {
  id: string;
  name: string;
  category: string;
  consultant_count: number;
}

export interface SkillRef {
  id: string;
  name: string;
  category: string;
}

export interface ConsultantSkill {
  skill_id: string;
  name: string;
  category: string;
  proficiency: number;
  years_experience: number;
}

export interface ConsultantSummary {
  id: string;
  email: string;
  display_name: string;
  title: string | null;
  timezone: string | null;
  region: string | null;
}

export interface ConsultantListItem extends ConsultantSummary {
  top_skills: string[];
  active_project_count: number;
}

export interface Membership {
  project_id: string;
  project_name: string;
  client_name: string;
  status: ProjectStatus;
  role: string | null;
}

export interface ConsultantDetail extends ConsultantSummary {
  bio: string | null;
  skills: ConsultantSkill[];
  projects: Membership[];
  created_at: string;
}

export interface ProfileUpdate {
  display_name: string;
  title: string | null;
  timezone: string | null;
  region: string | null;
  bio: string | null;
}

export interface Project {
  id: string;
  name: string;
  client_name: string;
  industry: string | null;
  description: string | null;
  status: ProjectStatus;
  start_date: string | null;
  end_date: string | null;
  created_by: string | null;
  created_at: string;
  updated_at: string;
  members: { consultant: ConsultantSummary; role: string | null }[];
  skills: SkillRef[];
  is_member: boolean;
}

export interface ProjectInput {
  name: string;
  client_name: string;
  industry?: string | null;
  description?: string | null;
  status?: ProjectStatus;
  start_date?: string | null;
  end_date?: string | null;
  role?: string | null;
  skill_ids?: string[];
}

export interface MatchedSkill {
  skill_id: string;
  name: string;
  proficiency: number;
  proficiency_label: string;
  years_experience: number;
  used_on_projects: string[];
}

export interface DiscoveryResult {
  consultant: ConsultantSummary;
  score: number;
  matched_count: number;
  requested_count: number;
  matched_skills: MatchedSkill[];
  reasons: string[];
  active_projects: string[];
}

export interface KnowledgeRequest {
  id: string;
  requester: ConsultantSummary;
  recipient: ConsultantSummary;
  skill: SkillRef | null;
  project: { id: string; name: string } | null;
  request_type: RequestType;
  topic: string;
  message: string;
  preferred_timeframe: string | null;
  status: RequestStatus;
  response_note: string | null;
  created_at: string;
  updated_at: string;
  responded_at: string | null;
  my_role: "requester" | "recipient";
  allowed_actions: RequestAction[];
}

export interface KnowledgeRequestInput {
  recipient_id: string;
  request_type: RequestType;
  topic: string;
  message: string;
  skill_id?: string | null;
  project_id?: string | null;
  preferred_timeframe?: string | null;
}

export interface RequestCounts {
  inbox_pending: number;
  outbox_pending: number;
  accepted: number;
}

export const PROFICIENCY_LABELS: Record<number, string> = {
  1: "Beginner",
  2: "Working knowledge",
  3: "Proficient",
  4: "Advanced",
  5: "Expert",
};
