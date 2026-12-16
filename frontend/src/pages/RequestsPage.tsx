import { useState } from "react";
import { api } from "../api";
import { Empty, ErrorBanner, Loading } from "../components/common";
import { RequestCard } from "../components/RequestCard";
import { useApp } from "../context";
import { useAsync } from "../hooks";
import type { RequestStatus } from "../types";

type Box = "inbox" | "outbox";

export default function RequestsPage() {
  const { reloadCounts } = useApp();
  const [box, setBox] = useState<Box>("inbox");
  const [status, setStatus] = useState<RequestStatus | "">("");
  const { data, setData, error, loading, reload } = useAsync(() => api.requests(box, status || undefined), [box, status]);

  return (
    <section>
      <div className="page-head">
        <h1>Knowledge requests</h1>
        <p className="muted">Sessions and reviews you've been asked for (inbox) and that you've asked for (sent).</p>
      </div>
      <div className="toolbar">
        <div className="tabs" role="tablist">
          <button role="tab" aria-selected={box === "inbox"} className={box === "inbox" ? "tab active" : "tab"} onClick={() => setBox("inbox")}>
            Inbox
          </button>
          <button role="tab" aria-selected={box === "outbox"} className={box === "outbox" ? "tab active" : "tab"} onClick={() => setBox("outbox")}>
            Sent
          </button>
        </div>
        <select value={status} onChange={(e) => setStatus(e.target.value as RequestStatus | "")} aria-label="Filter by status">
          <option value="">All statuses</option>
          {["pending", "accepted", "completed", "declined", "cancelled"].map((s) => (
            <option key={s} value={s}>{s}</option>
          ))}
        </select>
      </div>
      <ErrorBanner message={error} onRetry={() => void reload()} />
      {loading && <Loading />}
      {!loading && data?.length === 0 && (
        <Empty>{box === "inbox" ? "No one has asked you for help yet." : "You haven't sent any requests. Use Discover to find an expert."}</Empty>
      )}
      <div className="stack">
        {data?.map((r) => (
          <RequestCard
            key={r.id}
            request={r}
            onChanged={(updated) => {
              setData(data.map((x) => (x.id === updated.id ? updated : x)));
              void reloadCounts();
            }}
          />
        ))}
      </div>
    </section>
  );
}
