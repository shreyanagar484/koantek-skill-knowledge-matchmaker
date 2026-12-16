import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import type { KnowledgeRequest } from "../types";
import { RequestCard } from "./RequestCard";

const person = (id: string, name: string) => ({ id, email: `${id}@x.com`, display_name: name, title: null, timezone: "Europe/London", region: null });

const base: KnowledgeRequest = {
  id: "r1",
  requester: person("a", "Ana"),
  recipient: person("b", "Ben"),
  skill: { id: "s1", name: "MLflow", category: "ML" },
  project: null,
  request_type: "review",
  topic: "Review my model registry setup",
  message: "Please take a look",
  preferred_timeframe: null,
  status: "pending",
  response_note: null,
  created_at: "2026-12-01T10:00:00Z",
  updated_at: "2026-12-01T10:00:00Z",
  responded_at: null,
  my_role: "recipient",
  allowed_actions: ["accepted", "declined"],
};

describe("RequestCard", () => {
  it("shows only the actions the backend allows and sends the note", async () => {
    const updated = { ...base, status: "accepted" as const, allowed_actions: ["completed" as const], response_note: "Thu?" };
    const updateFn = vi.fn().mockResolvedValue(updated);
    const onChanged = vi.fn();
    render(<MemoryRouter><RequestCard request={base} onChanged={onChanged} updateFn={updateFn} /></MemoryRouter>);

    expect(screen.getByRole("link", { name: "Ana" })).toHaveAttribute("href", "/people/a");
    expect(screen.getByRole("button", { name: "Accept" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Decline" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Mark completed" })).not.toBeInTheDocument();

    fireEvent.change(screen.getByLabelText("Response note"), { target: { value: "Thu?" } });
    fireEvent.click(screen.getByRole("button", { name: "Accept" }));
    await waitFor(() => expect(onChanged).toHaveBeenCalledWith(updated));
    expect(updateFn).toHaveBeenCalledWith("r1", "accepted", "Thu?");
  });

  it("hides actions for terminal requests", () => {
    render(<MemoryRouter><RequestCard request={{ ...base, status: "declined", allowed_actions: [] }} onChanged={() => {}} /></MemoryRouter>);
    expect(screen.queryByRole("button")).not.toBeInTheDocument();
    expect(screen.getByText("declined")).toBeInTheDocument();
  });
});
