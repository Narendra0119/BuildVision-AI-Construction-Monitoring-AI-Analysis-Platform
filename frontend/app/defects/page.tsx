"use client";

import Link from "next/link";
import { ChangeEvent, FormEvent, useCallback, useEffect, useMemo, useState } from "react";
import {
  apiRequest,
  ApiError,
  clearAccessToken,
  getAccessToken,
} from "../../lib/api";

type User = {
  id: number;
  full_name: string;
  email: string;
  roles: string[];
};

type Project = { id: number; name: string };
type Site = { id: number; name: string };
type Participant = { id: number; full_name: string; email: string };
type DefectStatus = "open" | "in_progress" | "resolved" | "closed";
type Defect = {
  id: number;
  project_id: number;
  site_id: number | null;
  title: string;
  description: string;
  severity: "low" | "medium" | "high" | "critical";
  priority: "low" | "medium" | "high" | "urgent";
  status: DefectStatus;
  review_status: "pending" | "approved" | "rejected";
  review_note: string | null;
  creator: { id: number; full_name: string };
  assignee: { id: number; full_name: string } | null;
  photos: { id: number; media_id: number; original_filename: string }[];
  created_at: string;
  resolved_at: string | null;
};
type Comment = {
  id: number;
  author: { id: number; full_name: string };
  body: string;
  created_at: string;
};
type History = {
  id: number;
  actor: { id: number; full_name: string };
  event_type: string;
  changes: Record<string, unknown>;
  created_at: string;
};
type DefectDetails = { comments: Comment[]; history: History[] };

const severityValues = ["low", "medium", "high", "critical"] as const;
const priorityValues = ["low", "medium", "high", "urgent"] as const;
const statusValues: DefectStatus[] = ["open", "in_progress", "resolved", "closed"];

function formatTime(value: string) {
  return new Intl.DateTimeFormat(undefined, {
    dateStyle: "medium",
    timeStyle: "short",
  }).format(new Date(value));
}

export default function DefectsPage() {
  const [token, setToken] = useState<string | null>(null);
  const [user, setUser] = useState<User | null>(null);
  const [projects, setProjects] = useState<Project[]>([]);
  const [selectedProjectId, setSelectedProjectId] = useState("");
  const [sites, setSites] = useState<Site[]>([]);
  const [participants, setParticipants] = useState<Participant[]>([]);
  const [defects, setDefects] = useState<Defect[]>([]);
  const [adminQueue, setAdminQueue] = useState<Defect[]>([]);
  const [details, setDetails] = useState<Record<number, DefectDetails>>({});
  const [expandedId, setExpandedId] = useState<number | null>(null);
  const [commentDrafts, setCommentDrafts] = useState<Record<number, string>>({});
  const [reviewNotes, setReviewNotes] = useState<Record<number, string>>({});
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [siteId, setSiteId] = useState("");
  const [assigneeId, setAssigneeId] = useState("");
  const [severity, setSeverity] = useState<(typeof severityValues)[number]>("medium");
  const [priority, setPriority] = useState<(typeof priorityValues)[number]>("medium");
  const [photos, setPhotos] = useState<File[]>([]);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const isAdmin = user?.roles.includes("admin") ?? false;
  const selectedProject = useMemo(
    () => projects.find((project) => String(project.id) === selectedProjectId) ?? null,
    [projects, selectedProjectId],
  );
  const projectDefects = useMemo(
    () => defects.filter((defect) => String(defect.project_id) === selectedProjectId),
    [defects, selectedProjectId],
  );

  const loadData = useCallback(async (accessToken: string) => {
    setLoading(true);
    setError("");
    try {
      const [currentUser, projectData] = await Promise.all([
        apiRequest<User>("/auth/me", {}, accessToken),
        apiRequest<Project[]>("/projects", {}, accessToken),
      ]);
      const defectLists = await Promise.all(
        projectData.map((project) =>
          apiRequest<Defect[]>(`/projects/${project.id}/defects`, {}, accessToken),
        ),
      );
      setUser(currentUser);
      setProjects(projectData);
      setDefects(defectLists.flat());
      setDetails({});
      setSelectedProjectId((current) =>
        projectData.some((project) => String(project.id) === current)
          ? current
          : String(projectData[0]?.id ?? ""),
      );
      if (currentUser.roles.includes("admin")) {
        setAdminQueue(
          await apiRequest<Defect[]>("/admin/defects", {}, accessToken),
        );
      } else {
        setAdminQueue([]);
      }
      setToken(accessToken);
    } catch (loadError) {
      if (loadError instanceof ApiError && loadError.status === 401) {
        clearAccessToken();
        setToken(null);
      }
      setError(loadError instanceof Error ? loadError.message : "Unable to load defects.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    const storedToken = getAccessToken();
    if (storedToken) {
      setToken(storedToken);
      void loadData(storedToken);
    } else {
      setLoading(false);
    }
  }, [loadData]);

  useEffect(() => {
    if (!token || !selectedProjectId) {
      setSites([]);
      setParticipants([]);
      return;
    }
    let active = true;
    Promise.all([
      apiRequest<Site[]>(`/projects/${selectedProjectId}/sites`, {}, token),
      apiRequest<Participant[]>(
        `/projects/${selectedProjectId}/participants`,
        {},
        token,
      ),
    ])
      .then(([siteData, participantData]) => {
        if (!active) return;
        setSites(siteData);
        setParticipants(participantData);
      })
      .catch((requestError: unknown) => {
        if (active) {
          setError(
            requestError instanceof Error
              ? requestError.message
              : "Could not load project sites and participants.",
          );
        }
      });
    return () => {
      active = false;
    };
  }, [selectedProjectId, token]);

  function choosePhotos(event: ChangeEvent<HTMLInputElement>) {
    const chosen = Array.from(event.target.files ?? []);
    const invalid = chosen.find(
      (file) =>
        !["image/jpeg", "image/png", "image/webp"].includes(file.type) ||
        file.size > 10 * 1024 * 1024,
    );
    if (invalid) {
      setError("Choose JPEG, PNG, or WebP photographs no larger than 10 MB each.");
      setPhotos([]);
      event.target.value = "";
      return;
    }
    if (chosen.length > 10) {
      setError("Attach no more than 10 photographs to a defect.");
      setPhotos([]);
      event.target.value = "";
      return;
    }
    setError("");
    setPhotos(chosen);
  }

  async function createDefect(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!token || !selectedProjectId || saving) return;
    if (photos.length > 0 && !siteId) {
      setError("Select a site to upload supporting photographs.");
      return;
    }
    setSaving(true);
    setError("");
    setNotice("");
    let created: Defect | null = null;
    try {
      created = await apiRequest<Defect>(
        `/projects/${selectedProjectId}/defects`,
        {
          method: "POST",
          body: JSON.stringify({
            title: title.trim(),
            description: description.trim(),
            site_id: siteId ? Number(siteId) : null,
            assigned_to_id: assigneeId ? Number(assigneeId) : null,
            severity,
            priority,
          }),
        },
        token,
      );
      for (const photo of photos) {
        const formData = new FormData();
        formData.append("file", photo);
        const media = await apiRequest<{ id: number }>(
          `/projects/${selectedProjectId}/media?site_id=${siteId}`,
          { method: "POST", body: formData },
          token,
        );
        await apiRequest<Defect>(
          `/projects/${selectedProjectId}/defects/${created.id}/photos`,
          {
            method: "POST",
            body: JSON.stringify({ media_id: media.id }),
          },
          token,
        );
      }
      setTitle("");
      setDescription("");
      setAssigneeId("");
      setSeverity("medium");
      setPriority("medium");
      setPhotos([]);
      await loadData(token);
      setNotice("Defect saved.");
    } catch (requestError) {
      const message = created
        ? `Defect ${created.id} was saved, but a supporting photo could not be uploaded or attached: ${requestError instanceof Error ? requestError.message : "Request failed"}`
        : requestError instanceof Error
          ? requestError.message
          : "Unable to create defect.";
      if (created) await loadData(token);
      setError(message);
    } finally {
      setSaving(false);
    }
  }

  async function updateStatus(defect: Defect, status: DefectStatus) {
    if (!token) return;
    setError("");
    try {
      await apiRequest<Defect>(
        `/projects/${defect.project_id}/defects/${defect.id}`,
        { method: "PATCH", body: JSON.stringify({ status }) },
        token,
      );
      await loadData(token);
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : "Unable to update status.");
    }
  }

  async function showDetails(defect: Defect) {
    if (expandedId === defect.id) {
      setExpandedId(null);
      return;
    }
    setExpandedId(defect.id);
    if (details[defect.id] || !token) return;
    try {
      const [comments, history] = await Promise.all([
        apiRequest<Comment[]>(
          `/projects/${defect.project_id}/defects/${defect.id}/comments`,
          {},
          token,
        ),
        apiRequest<History[]>(
          `/projects/${defect.project_id}/defects/${defect.id}/history`,
          {},
          token,
        ),
      ]);
      setDetails((current) => ({ ...current, [defect.id]: { comments, history } }));
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : "Unable to load defect history.");
    }
  }

  async function addComment(event: FormEvent<HTMLFormElement>, defect: Defect) {
    event.preventDefault();
    if (!token) return;
    const body = commentDrafts[defect.id]?.trim();
    if (!body) return;
    try {
      await apiRequest<Comment>(
        `/projects/${defect.project_id}/defects/${defect.id}/comments`,
        { method: "POST", body: JSON.stringify({ body }) },
        token,
      );
      setCommentDrafts((current) => ({ ...current, [defect.id]: "" }));
      const [comments, history] = await Promise.all([
        apiRequest<Comment[]>(
          `/projects/${defect.project_id}/defects/${defect.id}/comments`,
          {},
          token,
        ),
        apiRequest<History[]>(
          `/projects/${defect.project_id}/defects/${defect.id}/history`,
          {},
          token,
        ),
      ]);
      setDetails((current) => ({
        ...current,
        [defect.id]: { comments, history },
      }));
      setExpandedId(defect.id);
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : "Unable to add comment.");
    }
  }

  async function reviewDefect(defectId: number, decision: "approved" | "rejected") {
    if (!token) return;
    try {
      await apiRequest<Defect>(
        `/admin/defects/${defectId}/review`,
        {
          method: "PATCH",
          body: JSON.stringify({
            review_status: decision,
            review_note: reviewNotes[defectId]?.trim() || null,
          }),
        },
        token,
      );
      setReviewNotes((current) => ({ ...current, [defectId]: "" }));
      await loadData(token);
      setNotice(`Defect ${defectId} ${decision}.`);
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : "Unable to review defect.");
    }
  }

  return (
    <main className="progress-page defect-page">
      <header className="progress-topbar">
        <Link className="management-brand" href="/">
          <span className="brand-mark"><i /><i /><i /><i /></span>
          <span>buildvision <b>AI</b></span>
        </Link>
        <Link className="management-back" href="/">Back to dashboard</Link>
      </header>
      <div className="progress-content">
        <div className="progress-breadcrumb"><Link href="/">Dashboard</Link><span>/</span><strong>Defects</strong></div>
        <div className="progress-heading">
          <div>
            <p className="eyebrow">WORKSPACE / QUALITY</p>
            <h1>Defect management</h1>
            <p>Record site issues, assign follow-up, and preserve resolution history.</p>
          </div>
          {token && <button className="button-secondary" disabled={loading} onClick={() => void loadData(token)}>Refresh</button>}
        </div>

        {!token && !loading && (
          <div className="management-empty">
            <h2>Sign in to review defects</h2>
            <p>Use your BuildVision account to access project defect records.</p>
            <Link className="button-primary" href="/">Go to dashboard</Link>
          </div>
        )}
        {loading && <div className="management-loading">Loading project defects…</div>}
        {error && <div className="management-alert" role="alert">{error}</div>}
        {notice && <div className="media-success" role="status">{notice}</div>}

        {token && !loading && (
          <>
            {isAdmin && (
              <section className="management-panel defect-admin-queue">
                <div className="management-panel-heading">
                  <div><h2>Pending admin review</h2><p>{adminQueue.length} defect{adminQueue.length === 1 ? "" : "s"} awaiting decision</p></div>
                </div>
                {adminQueue.length === 0 ? (
                  <p className="defect-empty">No defects are awaiting review.</p>
                ) : (
                  <div className="defect-review-list">
                    {adminQueue.map((defect) => (
                      <article className="defect-review-item" key={defect.id}>
                        <div><strong>{defect.title}</strong><span>{projects.find((project) => project.id === defect.project_id)?.name ?? `Project ${defect.project_id}`} · {defect.severity} severity · {defect.priority} priority</span></div>
                        <input
                          aria-label={`Review note for ${defect.title}`}
                          maxLength={2000}
                          placeholder="Optional review note"
                          value={reviewNotes[defect.id] ?? ""}
                          onChange={(event) => setReviewNotes((current) => ({ ...current, [defect.id]: event.target.value }))}
                        />
                        <div className="defect-actions">
                          <button className="button-secondary" onClick={() => void reviewDefect(defect.id, "rejected")}>Reject</button>
                          <button className="button-primary" onClick={() => void reviewDefect(defect.id, "approved")}>Approve</button>
                        </div>
                      </article>
                    ))}
                  </div>
                )}
              </section>
            )}

            {projects.length === 0 ? (
              <div className="management-empty">
                <h2>No accessible projects</h2>
                <p>Create or join a project before managing defects.</p>
                <Link className="button-primary" href="/projects">Open projects</Link>
              </div>
            ) : (
              <>
                <div className="defect-project-filter">
                  <label htmlFor="defect-project">Project</label>
                  <select
                    id="defect-project"
                    value={selectedProjectId}
                    onChange={(event) => { setSelectedProjectId(event.target.value); setSiteId(""); setAssigneeId(""); }}
                  >
                    {projects.map((project) => <option key={project.id} value={project.id}>{project.name}</option>)}
                  </select>
                </div>

                <section className="management-panel defect-create-panel">
                  <div className="management-panel-heading">
                    <div><h2>Report a defect</h2><p>All fields are stored against the selected project.</p></div>
                  </div>
                  <form className="defect-create-form" onSubmit={createDefect}>
                    <label htmlFor="defect-title">Title</label>
                    <input id="defect-title" required maxLength={200} value={title} onChange={(event) => setTitle(event.target.value)} />
                    <label htmlFor="defect-description">Description</label>
                    <textarea id="defect-description" required maxLength={4000} rows={3} value={description} onChange={(event) => setDescription(event.target.value)} />
                    <div className="project-form-row">
                      <div><label htmlFor="defect-severity">Severity</label><select id="defect-severity" value={severity} onChange={(event) => setSeverity(event.target.value as typeof severity)}>{severityValues.map((value) => <option key={value} value={value}>{value}</option>)}</select></div>
                      <div><label htmlFor="defect-priority">Priority</label><select id="defect-priority" value={priority} onChange={(event) => setPriority(event.target.value as typeof priority)}>{priorityValues.map((value) => <option key={value} value={value}>{value}</option>)}</select></div>
                      <div><label htmlFor="defect-site">Site</label><select id="defect-site" value={siteId} onChange={(event) => setSiteId(event.target.value)}><option value="">No site</option>{sites.map((site) => <option key={site.id} value={site.id}>{site.name}</option>)}</select></div>
                      <div><label htmlFor="defect-assignee">Responsible user</label><select id="defect-assignee" value={assigneeId} onChange={(event) => setAssigneeId(event.target.value)}><option value="">Unassigned</option>{participants.map((participant) => <option key={participant.id} value={participant.id}>{participant.full_name}</option>)}</select></div>
                    </div>
                    <label htmlFor="defect-photos">Supporting photographs <span>(JPEG, PNG, WebP; up to 10 files)</span></label>
                    <input id="defect-photos" type="file" accept="image/jpeg,image/png,image/webp" multiple onChange={choosePhotos} />
                    <p className="defect-photo-hint">{photos.length ? `${photos.length} photograph${photos.length === 1 ? "" : "s"} selected. Select a site to upload them.` : "Images are privately uploaded through the project media API and linked to this defect."}</p>
                    <button className="button-primary" type="submit" disabled={saving || !selectedProject}>{saving ? "Saving defect…" : "Create defect"}</button>
                  </form>
                </section>

                <section className="defect-list-section">
                  <div className="management-panel-heading"><div><h2>{selectedProject?.name}: defects</h2><p>{projectDefects.length} record{projectDefects.length === 1 ? "" : "s"}</p></div></div>
                  {projectDefects.length === 0 ? (
                    <div className="management-empty-inline"><strong>No defects recorded</strong><span>Newly created defects will appear here.</span></div>
                  ) : (
                    <div className="defect-list">
                      {projectDefects.map((defect) => (
                        <article className="management-panel defect-card" key={defect.id}>
                          <div className="defect-card-heading">
                            <div><p className="eyebrow">DEFECT #{defect.id} · {defect.severity.toUpperCase()} SEVERITY · {defect.priority.toUpperCase()} PRIORITY</p><h3>{defect.title}</h3></div>
                            <select aria-label={`Status for ${defect.title}`} value={defect.status} onChange={(event) => void updateStatus(defect, event.target.value as DefectStatus)}>{statusValues.map((value) => <option key={value} value={value}>{value.replace("_", " ")}</option>)}</select>
                          </div>
                          <p className="defect-description">{defect.description}</p>
                          <div className="defect-meta"><span>Reported by {defect.creator.full_name}</span><span>{defect.assignee ? `Assigned to ${defect.assignee.full_name}` : "Unassigned"}</span><span>Review: {defect.review_status}</span><time>{formatTime(defect.created_at)}</time></div>
                          {defect.photos.length > 0 && <div className="defect-photo-list"><strong>Supporting photos</strong>{defect.photos.map((photo) => <span key={photo.id}>{photo.original_filename}</span>)}<Link href={`/projects/${defect.project_id}/media`}>Open project media</Link></div>}
                          {defect.review_note && <p className="defect-review-note">Admin note: {defect.review_note}</p>}
                          <div className="defect-card-footer"><button className="button-secondary" onClick={() => void showDetails(defect)}>{expandedId === defect.id ? "Hide history & comments" : "History & comments"}</button>{defect.resolved_at && <span>Resolved {formatTime(defect.resolved_at)}</span>}</div>
                          {expandedId === defect.id && (
                            <div className="defect-details">
                              <h4>Comments</h4>
                              {(details[defect.id]?.comments ?? []).map((comment) => <p className="defect-comment" key={comment.id}><strong>{comment.author.full_name}</strong> {comment.body}<time>{formatTime(comment.created_at)}</time></p>)}
                              <form className="defect-comment-form" onSubmit={(event) => void addComment(event, defect)}>
                                <input aria-label="Add a comment" maxLength={4000} placeholder="Add a comment…" value={commentDrafts[defect.id] ?? ""} onChange={(event) => setCommentDrafts((current) => ({ ...current, [defect.id]: event.target.value }))} required />
                                <button className="button-primary" type="submit">Comment</button>
                              </form>
                              <h4>Audit and resolution history</h4>
                              {(details[defect.id]?.history ?? []).map((entry) => <p className="defect-history-entry" key={entry.id}><strong>{entry.actor.full_name}</strong> · {entry.event_type.replace(/_/g, " ")}<time>{formatTime(entry.created_at)}</time><code>{JSON.stringify(entry.changes)}</code></p>)}
                            </div>
                          )}
                        </article>
                      ))}
                    </div>
                  )}
                </section>
              </>
            )}
          </>
        )}
      </div>
    </main>
  );
}
