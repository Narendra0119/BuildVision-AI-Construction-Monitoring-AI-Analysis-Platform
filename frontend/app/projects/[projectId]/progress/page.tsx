"use client";

import Link from "next/link";
import { FormEvent, useCallback, useEffect, useMemo, useState } from "react";
import { useParams } from "next/navigation";
import { apiRequest, getAccessToken } from "../../../../lib/api";

type Project = {
  id: number;
  name: string;
  description: string | null;
};

type ProgressEntry = {
  id: number;
  project_id: number;
  created_by_id: number;
  author: {
    id: number;
    full_name: string;
    email: string;
  };
  progress_date: string;
  planned_percent: string;
  actual_percent: string;
  work_description: string;
  completed_activities: string[];
  pending_activities: string[];
  recorded_at: string;
};

type ProgressInput = {
  progress_date: string;
  planned_percent: string;
  actual_percent: string;
  work_description: string;
  completed_activities: string[];
  pending_activities: string[];
};

function localDateToday() {
  const now = new Date();
  return `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}-${String(now.getDate()).padStart(2, "0")}`;
}

function formatDate(value: string) {
  return new Intl.DateTimeFormat("en-US", {
    month: "short",
    day: "numeric",
    year: "numeric",
    timeZone: "UTC",
  }).format(new Date(`${value}T00:00:00Z`));
}

function formatTimestamp(value: string) {
  return new Intl.DateTimeFormat("en-US", {
    month: "short",
    day: "numeric",
    year: "numeric",
    hour: "numeric",
    minute: "2-digit",
  }).format(new Date(value));
}

function percent(value: string | number) {
  return `${Number(value).toFixed(2).replace(/\.?0+$/, "")}%`;
}

function percentagePoints(value: number) {
  const formatted = percent(value).replace("%", "");
  return `${value > 0 ? "+" : ""}${formatted} pp`;
}

function activityLines(value: string) {
  return value
    .split("\n")
    .map((item) => item.trim())
    .filter(Boolean);
}

export default function ProjectProgressPage() {
  const params = useParams<{ projectId: string }>();
  const projectId = Number(params.projectId);
  const [token, setToken] = useState<string | null>(null);
  const [project, setProject] = useState<Project | null>(null);
  const [history, setHistory] = useState<ProgressEntry[]>([]);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [progressDate, setProgressDate] = useState("");
  const [plannedPercent, setPlannedPercent] = useState("");
  const [actualPercent, setActualPercent] = useState("");
  const [workDescription, setWorkDescription] = useState("");
  const [completedActivities, setCompletedActivities] = useState("");
  const [pendingActivities, setPendingActivities] = useState("");

  const loadData = useCallback(
    async (accessToken: string) => {
      setLoading(true);
      setError("");
      try {
        const [projectData, progressData] = await Promise.all([
          apiRequest<Project>(`/projects/${projectId}`, {}, accessToken),
          apiRequest<ProgressEntry[]>(
            `/projects/${projectId}/progress`,
            {},
            accessToken,
          ),
        ]);
        setProject(projectData);
        setHistory(progressData);
        setToken(accessToken);
      } catch (loadError) {
        setError(
          loadError instanceof Error
            ? loadError.message
            : "Unable to load project progress.",
        );
      } finally {
        setLoading(false);
      }
    },
    [projectId],
  );

  useEffect(() => {
    setProgressDate(localDateToday());
    if (!Number.isSafeInteger(projectId) || projectId < 1) {
      setError("404: Invalid project id");
      setLoading(false);
      return;
    }
    const storedToken = getAccessToken();
    if (storedToken) {
      setToken(storedToken);
      void loadData(storedToken);
    } else {
      setLoading(false);
    }
  }, [loadData]);

  const latest = history[0] ?? null;
  const variance = useMemo(() => {
    if (!latest) return null;
    return Number(latest.actual_percent) - Number(latest.planned_percent);
  }, [latest]);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!token) return;
    setError("");
    setSaving(true);
    const payload: ProgressInput = {
      progress_date: progressDate,
      planned_percent: plannedPercent,
      actual_percent: actualPercent,
      work_description: workDescription.trim(),
      completed_activities: activityLines(completedActivities),
      pending_activities: activityLines(pendingActivities),
    };
    try {
      await apiRequest<ProgressEntry>(
        `/projects/${projectId}/progress`,
        { method: "POST", body: JSON.stringify(payload) },
        token,
      );
      setPlannedPercent("");
      setActualPercent("");
      setWorkDescription("");
      setCompletedActivities("");
      setPendingActivities("");
      setProgressDate(localDateToday());
      await loadData(token);
    } catch (submitError) {
      setError(
        submitError instanceof Error
          ? submitError.message
          : "Unable to save progress update.",
      );
    } finally {
      setSaving(false);
    }
  }

  const isForbidden = error.startsWith("403:");
  const isUnauthorized = error.startsWith("401:");
  const hasAccessError = error.startsWith("404:") || isForbidden || isUnauthorized;

  return (
    <main className="progress-page">
      <header className="progress-topbar">
        <Link className="management-brand" href="/">
          <span className="brand-mark"><i /><i /><i /><i /></span>
          <span>buildvision <b>AI</b></span>
        </Link>
        <Link className="management-back" href="/">Back to dashboard</Link>
      </header>

      <div className="progress-content">
        <div className="progress-breadcrumb">
          <Link href="/">Dashboard</Link><span>/</span>
          <span>{project?.name ?? `Project ${projectId}`}</span><span>/</span>
          <strong>Progress</strong>
        </div>
        <div className="progress-heading">
          <div>
            <p className="eyebrow">CONSTRUCTION TRACKING</p>
            <h1>{project?.name ?? "Project progress"}</h1>
            <p>Daily updates and planned-versus-actual progress history.</p>
          </div>
          <div className="progress-heading-actions">
            <Link className="button-secondary" href={`/projects/${projectId}/media`}>Site media</Link>
            <Link className="button-secondary" href="/">Dashboard</Link>
          </div>
        </div>

        {error && (
          <div className="management-alert" role="alert">
            <strong>
              {isForbidden
                ? "Access denied."
                : isUnauthorized
                  ? "Your session has expired."
                : error.startsWith("404:")
                  ? "Project unavailable."
                  : "Progress request failed."}
            </strong>{" "}
            {isUnauthorized
              ? "Return to the dashboard and sign in again."
              : hasAccessError
              ? "You need project membership, project manager assignment, or administrator access to view and submit progress."
              : error}
            {!token && <Link href="/"> Return to sign in</Link>}
            {token && !hasAccessError && (
              <button onClick={() => void loadData(token)}>Try again</button>
            )}
          </div>
        )}

        {loading ? (
          <div className="management-loading">Loading progress history…</div>
        ) : !token ? (
          <div className="management-empty">
            <h2>Sign in to view progress</h2>
            <p>Connect an account with access to this project.</p>
            <Link className="button-primary" href="/">Go to dashboard</Link>
          </div>
        ) : hasAccessError ? (
          <div className="management-empty">
            <h2>Project access required</h2>
            <p>Ask a project administrator to add you to this project.</p>
          </div>
        ) : (
          <>
            <section className="progress-summary-grid" aria-label="Latest progress comparison">
              <article className="progress-summary-card">
                <span>Latest actual progress</span>
                <strong>{latest ? percent(latest.actual_percent) : "—"}</strong>
                <small>{latest ? formatDate(latest.progress_date) : "No updates yet"}</small>
              </article>
              <article className="progress-summary-card">
                <span>Planned progress</span>
                <strong>{latest ? percent(latest.planned_percent) : "—"}</strong>
                <small>{latest ? "For the latest report date" : "No updates yet"}</small>
              </article>
              <article className="progress-summary-card">
                <span>Actual vs planned</span>
                <strong className={variance === null ? "" : variance >= 0 ? "variance-ahead" : "variance-behind"}>
                  {variance === null ? "—" : percentagePoints(variance)}
                </strong>
                <small>{variance === null ? "No comparison available" : variance >= 0 ? "On or ahead of plan" : "Behind plan"}</small>
              </article>
            </section>

            <section className="progress-module-grid">
              <article className="management-panel progress-entry-panel">
                <div className="management-panel-heading">
                  <div>
                    <h2>Add daily update</h2>
                    <p>Record the site progress for a reporting date.</p>
                  </div>
                </div>
                <form className="progress-entry-form" onSubmit={submit}>
                  <label htmlFor="progress-date">Progress date</label>
                  <input
                    id="progress-date"
                    type="date"
                    required
                    value={progressDate}
                    onChange={(event) => setProgressDate(event.target.value)}
                  />

                  <div className="project-form-row">
                    <div>
                      <label htmlFor="planned-percent">Planned progress (%)</label>
                      <input
                        id="planned-percent"
                        type="number"
                        min="0"
                        max="100"
                        step="0.01"
                        required
                        value={plannedPercent}
                        onChange={(event) => setPlannedPercent(event.target.value)}
                        placeholder="e.g. 45"
                      />
                    </div>
                    <div>
                      <label htmlFor="actual-percent">Actual progress (%)</label>
                      <input
                        id="actual-percent"
                        type="number"
                        min="0"
                        max="100"
                        step="0.01"
                        required
                        value={actualPercent}
                        onChange={(event) => setActualPercent(event.target.value)}
                        placeholder="e.g. 42.5"
                      />
                    </div>
                  </div>

                  <label htmlFor="work-description">Work description</label>
                  <textarea
                    id="work-description"
                    maxLength={4000}
                    required
                    rows={4}
                    value={workDescription}
                    onChange={(event) => setWorkDescription(event.target.value)}
                    placeholder="Describe the work performed and notable site conditions…"
                  />

                  <label htmlFor="completed-activities">Completed activities</label>
                  <textarea
                    id="completed-activities"
                    rows={3}
                    value={completedActivities}
                    onChange={(event) => setCompletedActivities(event.target.value)}
                    placeholder={"Enter one activity per line\nExample: Level 2 slab poured"}
                  />

                  <label htmlFor="pending-activities">Pending activities</label>
                  <textarea
                    id="pending-activities"
                    rows={3}
                    value={pendingActivities}
                    onChange={(event) => setPendingActivities(event.target.value)}
                    placeholder={"Enter one activity per line\nExample: Level 3 reinforcement"}
                  />
                  <p className="activity-input-hint">Up to 50 activities in each list; blank lines are ignored.</p>
                  {error && !hasAccessError && (
                    <p className="form-error" role="alert">{error}</p>
                  )}
                  <button
                    className="button-primary progress-submit"
                    type="submit"
                    disabled={saving || !progressDate || !plannedPercent || !actualPercent || !workDescription.trim()}
                  >
                    {saving ? "Saving update…" : "Save progress update"}
                  </button>
                </form>
              </article>

              <article className="management-panel progress-history-panel">
                <div className="management-panel-heading">
                  <div>
                    <h2>Progress history</h2>
                    <p>{history.length} update{history.length === 1 ? "" : "s"} · sorted by progress date</p>
                  </div>
                  <button
                    className="button-secondary"
                    onClick={() => token && void loadData(token)}
                    disabled={loading}
                  >
                    Refresh
                  </button>
                </div>
                {history.length === 0 ? (
                  <div className="management-empty-inline">
                    <strong>No progress updates yet</strong>
                    <span>The first saved update will appear here.</span>
                  </div>
                ) : (
                  <div className="progress-history-scroll">
                    <table className="progress-history-table">
                      <thead>
                        <tr>
                          <th>DATE</th>
                          <th>PLANNED</th>
                          <th>ACTUAL</th>
                          <th>VARIANCE</th>
                          <th>REPORTED BY</th>
                          <th>DETAILS</th>
                        </tr>
                      </thead>
                      <tbody>
                        {history.map((entry) => {
                          const difference =
                            Number(entry.actual_percent) -
                            Number(entry.planned_percent);
                          return (
                            <tr key={entry.id}>
                              <td>{formatDate(entry.progress_date)}</td>
                              <td>{percent(entry.planned_percent)}</td>
                              <td><strong>{percent(entry.actual_percent)}</strong></td>
                              <td className={difference >= 0 ? "variance-ahead" : "variance-behind"}>
                                {percentagePoints(difference)}
                              </td>
                              <td>
                                <span className="progress-author">{entry.author.full_name}</span>
                                <time dateTime={entry.recorded_at}>{formatTimestamp(entry.recorded_at)}</time>
                              </td>
                              <td>
                                <details className="progress-details">
                                  <summary>View</summary>
                                  <div className="progress-details-content">
                                    <strong>Work description</strong>
                                    <p>{entry.work_description}</p>
                                    <div className="progress-activity-columns">
                                      <div>
                                        <strong>Completed</strong>
                                        {entry.completed_activities.length ? (
                                          <ul>{entry.completed_activities.map((activity, index) => <li key={`${entry.id}-done-${index}`}>{activity}</li>)}</ul>
                                        ) : <p>None recorded</p>}
                                      </div>
                                      <div>
                                        <strong>Pending</strong>
                                        {entry.pending_activities.length ? (
                                          <ul>{entry.pending_activities.map((activity, index) => <li key={`${entry.id}-pending-${index}`}>{activity}</li>)}</ul>
                                        ) : <p>None recorded</p>}
                                      </div>
                                    </div>
                                  </div>
                                </details>
                              </td>
                            </tr>
                          );
                        })}
                      </tbody>
                    </table>
                  </div>
                )}
              </article>
            </section>
          </>
        )}
      </div>
    </main>
  );
}
