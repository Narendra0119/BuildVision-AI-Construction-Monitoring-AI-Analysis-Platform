"use client";

import Link from "next/link";
import { FormEvent, useCallback, useEffect, useMemo, useState } from "react";
import { apiRequest, getAccessToken } from "../../lib/api";

const projectStatuses = [
  "planning",
  "active",
  "on_hold",
  "completed",
  "cancelled",
] as const;

type ProjectStatus = (typeof projectStatuses)[number];

type Manager = {
  id: number;
  full_name: string;
  email: string;
};

type Site = {
  id: number;
  name: string;
  location: string | null;
};

type Project = {
  id: number;
  name: string;
  description: string | null;
  created_by_id: number;
  project_manager_id: number | null;
  manager: Manager | null;
  start_date: string | null;
  end_date: string | null;
  budget: string | null;
  status: ProjectStatus;
  sites: Site[];
};

type ProjectInput = {
  name: string;
  description: string;
  project_manager_id: number | null;
  start_date: string | null;
  end_date: string | null;
  budget: string | null;
  status: ProjectStatus;
};

type AdminUser = Manager & {
  is_active: boolean;
  roles: string[];
};

function formatBudget(budget: string | null) {
  if (budget === null) return "Not set";
  return new Intl.NumberFormat("en-US", {
    style: "currency",
    currency: "USD",
    maximumFractionDigits: 2,
  }).format(Number(budget));
}

function formatDate(value: string | null) {
  if (!value) return "Not set";
  return new Intl.DateTimeFormat("en-US", {
    month: "short",
    day: "numeric",
    year: "numeric",
    timeZone: "UTC",
  }).format(new Date(`${value}T00:00:00Z`));
}

function ProjectForm({
  project,
  managers,
  onSave,
  onCancel,
}: {
  project: Project | null;
  managers: AdminUser[];
  onSave: (input: ProjectInput) => Promise<void>;
  onCancel: () => void;
}) {
  const [name, setName] = useState(project?.name ?? "");
  const [description, setDescription] = useState(project?.description ?? "");
  const [managerId, setManagerId] = useState(
    project?.project_manager_id?.toString() ?? "",
  );
  const [startDate, setStartDate] = useState(project?.start_date ?? "");
  const [endDate, setEndDate] = useState(project?.end_date ?? "");
  const [budget, setBudget] = useState(project?.budget ?? "");
  const [status, setStatus] = useState<ProjectStatus>(
    project?.status ?? "planning",
  );
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    if (startDate && endDate && endDate < startDate) {
      setError("The end date must be on or after the start date.");
      return;
    }

    setSaving(true);
    try {
      await onSave({
        name: name.trim(),
        description: description.trim(),
        project_manager_id: managerId ? Number(managerId) : null,
        start_date: startDate || null,
        end_date: endDate || null,
        budget: budget || null,
        status,
      });
    } catch (saveError) {
      setError(
        saveError instanceof Error ? saveError.message : "Unable to save project.",
      );
    } finally {
      setSaving(false);
    }
  }

  return (
    <div
      className="modal-backdrop"
      role="presentation"
      onMouseDown={(event) => {
        if (event.target === event.currentTarget && !saving) onCancel();
      }}
    >
      <section
        className="login-modal project-form-modal"
        role="dialog"
        aria-modal="true"
        aria-labelledby="project-form-title"
      >
        <button
          className="modal-close"
          aria-label="Close"
          disabled={saving}
          onClick={onCancel}
        >
          ×
        </button>
        <p className="eyebrow">PROJECT MANAGEMENT</p>
        <h2 id="project-form-title">
          {project ? "Edit project" : "Create project"}
        </h2>
        <form className="project-form" onSubmit={submit}>
          <label htmlFor="managed-project-name">Project name</label>
          <input
            id="managed-project-name"
            autoFocus
            maxLength={160}
            required
            value={name}
            onChange={(event) => setName(event.target.value)}
          />

          <label htmlFor="managed-project-description">Description</label>
          <textarea
            id="managed-project-description"
            maxLength={4000}
            rows={3}
            value={description}
            onChange={(event) => setDescription(event.target.value)}
          />

          <div className="project-form-row">
            <div>
              <label htmlFor="project-manager">Project manager</label>
              <select
                id="project-manager"
                value={managerId}
                onChange={(event) => setManagerId(event.target.value)}
              >
                <option value="">Unassigned</option>
                {project?.manager &&
                  !managers.some(
                    (manager) => manager.id === project.manager?.id,
                  ) && (
                    <option value={project.manager.id} disabled>
                      {project.manager.full_name} · inactive
                    </option>
                  )}
                {managers.map((manager) => (
                  <option key={manager.id} value={manager.id}>
                    {manager.full_name} · {manager.email}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label htmlFor="project-status">Status</label>
              <select
                id="project-status"
                value={status}
                onChange={(event) =>
                  setStatus(event.target.value as ProjectStatus)
                }
              >
                {projectStatuses.map((value) => (
                  <option key={value} value={value}>
                    {value.replace("_", " ")}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div className="project-form-row">
            <div>
              <label htmlFor="project-start-date">Start date</label>
              <input
                id="project-start-date"
                type="date"
                value={startDate}
                onChange={(event) => setStartDate(event.target.value)}
              />
            </div>
            <div>
              <label htmlFor="project-end-date">End date</label>
              <input
                id="project-end-date"
                type="date"
                min={startDate || undefined}
                value={endDate}
                onChange={(event) => setEndDate(event.target.value)}
              />
            </div>
          </div>

          <label htmlFor="project-budget">Budget (USD)</label>
          <input
            id="project-budget"
            type="number"
            min="0"
            max="999999999999.99"
            step="0.01"
            value={budget}
            onChange={(event) => setBudget(event.target.value)}
            placeholder="0.00"
          />
          {error && <p className="form-error" role="alert">{error}</p>}
          <div className="project-form-actions">
            <button
              className="button-secondary"
              type="button"
              disabled={saving}
              onClick={onCancel}
            >
              Cancel
            </button>
            <button
              className="button-primary"
              type="submit"
              disabled={saving || !name.trim()}
            >
              {saving ? "Saving…" : project ? "Save changes" : "Create project"}
            </button>
          </div>
        </form>
      </section>
    </div>
  );
}

export default function ProjectsPage() {
  const [token, setToken] = useState<string | null>(null);
  const [projects, setProjects] = useState<Project[]>([]);
  const [managers, setManagers] = useState<AdminUser[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [formProject, setFormProject] = useState<Project | null | undefined>();
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [deleteConfirm, setDeleteConfirm] = useState(false);
  const [siteName, setSiteName] = useState("");
  const [siteLocation, setSiteLocation] = useState("");
  const [siteError, setSiteError] = useState("");
  const [addingSite, setAddingSite] = useState(false);
  const [deletingProject, setDeletingProject] = useState(false);

  const loadData = useCallback(async (accessToken: string) => {
    setLoading(true);
    setError("");
    try {
      const [projectData, userData] = await Promise.all([
        apiRequest<Project[]>("/admin/projects", {}, accessToken),
        apiRequest<AdminUser[]>("/admin/users", {}, accessToken),
      ]);
      setProjects(projectData);
      setManagers(userData.filter((user) => user.is_active));
      setToken(accessToken);
    } catch (loadError) {
      setError(
        loadError instanceof Error
          ? loadError.message
          : "Unable to load project management data.",
      );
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

  const selectedProject = useMemo(
    () => projects.find((project) => project.id === selectedId) ?? null,
    [projects, selectedId],
  );

  async function saveProject(input: ProjectInput) {
    if (!token) throw new Error("Sign in as an administrator to continue.");
    const editing = formProject ?? null;
    const saved = await apiRequest<Project>(
      editing
        ? `/admin/projects/${editing.id}`
        : "/admin/projects",
      {
        method: editing ? "PATCH" : "POST",
        body: JSON.stringify(input),
      },
      token,
    );
    await loadData(token);
    setSelectedId(saved.id);
    setFormProject(undefined);
  }

  async function deleteProject() {
    if (!token || !selectedProject) return;
    setError("");
    setDeletingProject(true);
    try {
      await apiRequest<void>(
        `/admin/projects/${selectedProject.id}`,
        { method: "DELETE" },
        token,
      );
      setProjects((current) =>
        current.filter((project) => project.id !== selectedProject.id),
      );
      setSelectedId(null);
      setDeleteConfirm(false);
    } catch (deleteError) {
      setError(
        deleteError instanceof Error
          ? deleteError.message
          : "Unable to delete project.",
      );
    } finally {
      setDeletingProject(false);
    }
  }

  async function addSite(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!token || !selectedProject) return;
    setSiteError("");
    setAddingSite(true);
    try {
      const site = await apiRequest<Site & { project_id: number }>(
        `/admin/projects/${selectedProject.id}/sites`,
        {
          method: "POST",
          body: JSON.stringify({
            name: siteName.trim(),
            location: siteLocation.trim() || null,
          }),
        },
        token,
      );
      setProjects((current) =>
        current.map((project) =>
          project.id === selectedProject.id
            ? { ...project, sites: [...project.sites, site] }
            : project,
        ),
      );
      setSiteName("");
      setSiteLocation("");
    } catch (siteRequestError) {
      setSiteError(
        siteRequestError instanceof Error
          ? siteRequestError.message
          : "Unable to add construction site.",
      );
    } finally {
      setAddingSite(false);
    }
  }

  const isForbidden = error.startsWith("403:");

  return (
    <main className="management-page">
      <header className="management-topbar">
        <Link className="management-brand" href="/">
          <span className="brand-mark"><i /><i /><i /><i /></span>
          <span>buildvision <b>AI</b></span>
        </Link>
        <nav aria-label="Workspace navigation">
          <Link href="/">Overview</Link>
          <Link className="management-nav-active" href="/projects">Projects</Link>
        </nav>
        <Link className="management-back" href="/">Back to dashboard</Link>
      </header>

      <div className="management-content">
        <div className="management-heading">
          <div>
            <p className="eyebrow">WORKSPACE / PROJECTS</p>
            <h1>Project management</h1>
            <p>Create, plan, and manage your construction projects.</p>
          </div>
          <button
            className="button-primary"
            onClick={() => setFormProject(null)}
            disabled={!token || isForbidden}
          >
            + Create project
          </button>
        </div>

        {error && (
          <div className="management-alert" role="alert">
            <strong>{isForbidden ? "Administrator access required." : "Request failed."}</strong>{" "}
            {isForbidden
              ? "Only workspace administrators can manage projects."
              : error}
            {!token && <Link href="/"> Return to sign in</Link>}
            {token && !isForbidden && (
              <button onClick={() => void loadData(token)}>Try again</button>
            )}
          </div>
        )}

        {loading ? (
          <div className="management-loading">Loading projects…</div>
        ) : !token ? (
          <div className="management-empty">
            <h2>Sign in to manage projects</h2>
            <p>Connect an administrator account from the dashboard to continue.</p>
            <Link className="button-primary" href="/">Go to dashboard</Link>
          </div>
        ) : isForbidden ? (
          <div className="management-empty">
            <h2>Administrator access required</h2>
            <p>Your account can’t access project management.</p>
          </div>
        ) : (
          <div className="management-layout">
            <section className="management-panel project-list-panel">
              <div className="management-panel-heading">
                <div>
                  <h2>Projects</h2>
                  <p>{projects.length} project{projects.length === 1 ? "" : "s"}</p>
                </div>
              </div>
              {projects.length === 0 ? (
                <div className="management-empty-inline">
                  <strong>No projects yet</strong>
                  <span>Create a project to start planning your work.</span>
                </div>
              ) : (
                <div className="managed-project-list">
                  {projects.map((project) => (
                    <button
                      className={`managed-project-item ${selectedId === project.id ? "managed-project-selected" : ""}`}
                      key={project.id}
                      aria-label={`View details for ${project.name}`}
                      onClick={() => {
                        setSelectedId(project.id);
                        setDeleteConfirm(false);
                      }}
                    >
                      <span className="managed-project-marker" />
                      <span className="managed-project-main">
                        <strong>{project.name}</strong>
                        <small>{project.manager?.full_name ?? "No manager assigned"}</small>
                      </span>
                      <span className={`project-status status-${project.status}`}>
                        {project.status.replace("_", " ")}
                      </span>
                    </button>
                  ))}
                </div>
              )}
            </section>

            {selectedProject ? (
              <section className="management-panel project-detail-panel">
                <div className="management-panel-heading">
                  <div>
                    <p className="eyebrow">PROJECT DETAILS</p>
                    <h2>{selectedProject.name}</h2>
                  </div>
                  <div className="project-detail-actions">
                    <Link
                      className="button-secondary"
                      href={`/projects/${selectedProject.id}/progress`}
                    >
                      Progress history
                    </Link>
                    <Link
                      className="button-secondary"
                      href={`/projects/${selectedProject.id}/media`}
                    >
                      Site media
                    </Link>
                    <button
                      className="button-secondary"
                      onClick={() => setFormProject(selectedProject)}
                    >
                      Edit
                    </button>
                    <button
                      className="button-danger"
                      onClick={() => setDeleteConfirm(true)}
                    >
                      Delete
                    </button>
                  </div>
                </div>

                {deleteConfirm && (
                  <div className="delete-confirm" role="alertdialog" aria-label="Confirm project deletion">
                    <div>
                      <strong>Delete this project?</strong>
                      <p>This also removes its construction sites. This action cannot be undone.</p>
                    </div>
                    <button className="button-secondary" onClick={() => setDeleteConfirm(false)}>Cancel</button>
                    <button className="button-danger" disabled={deletingProject} onClick={() => void deleteProject()}>
                      {deletingProject ? "Deleting…" : "Delete project"}
                    </button>
                  </div>
                )}

                <p className="project-detail-description">
                  {selectedProject.description || "No project description provided."}
                </p>
                <div className="project-detail-grid">
                  <div><span>Project manager</span><strong>{selectedProject.manager?.full_name ?? "Unassigned"}</strong></div>
                  <div><span>Status</span><strong className={`project-status status-${selectedProject.status}`}>{selectedProject.status.replace("_", " ")}</strong></div>
                  <div><span>Start date</span><strong>{formatDate(selectedProject.start_date)}</strong></div>
                  <div><span>End date</span><strong>{formatDate(selectedProject.end_date)}</strong></div>
                  <div><span>Budget</span><strong>{formatBudget(selectedProject.budget)}</strong></div>
                  <div><span>Construction sites</span><strong>{selectedProject.sites.length}</strong></div>
                </div>

                <div className="project-sites-section">
                  <div className="management-panel-heading">
                    <div>
                      <h3>Construction sites</h3>
                      <p>Sites associated with this project</p>
                    </div>
                  </div>
                  {selectedProject.sites.length ? (
                    <ul className="project-site-list">
                      {selectedProject.sites.map((site) => (
                        <li key={site.id}>
                          <span className="site-pin">⌖</span>
                          <span><strong>{site.name}</strong><small>{site.location || "Location not set"}</small></span>
                        </li>
                      ))}
                    </ul>
                  ) : (
                    <p className="empty-site-message">No construction sites have been added.</p>
                  )}
                  <form className="add-site-form" onSubmit={addSite}>
                    <h4>Add a construction site</h4>
                    <div className="project-form-row">
                      <input
                        aria-label="Site name"
                        maxLength={160}
                        required
                        value={siteName}
                        onChange={(event) => setSiteName(event.target.value)}
                        placeholder="Site name"
                      />
                      <input
                        aria-label="Site location"
                        maxLength={255}
                        value={siteLocation}
                        onChange={(event) => setSiteLocation(event.target.value)}
                        placeholder="Location (optional)"
                      />
                      <button className="button-primary" type="submit" disabled={addingSite || !siteName.trim()}>
                        {addingSite ? "Adding…" : "Add site"}
                      </button>
                    </div>
                    {siteError && <p className="form-error" role="alert">{siteError}</p>}
                  </form>
                </div>
              </section>
            ) : (
              <section className="management-panel project-detail-empty">
                <div className="management-empty">
                  <h2>Select a project</h2>
                  <p>Choose a project to view its schedule, budget, manager, and sites.</p>
                </div>
              </section>
            )}
          </div>
        )}
      </div>

      {formProject !== undefined && (
        <ProjectForm
          key={formProject?.id ?? "new"}
          project={formProject}
          managers={managers}
          onSave={saveProject}
          onCancel={() => setFormProject(undefined)}
        />
      )}
    </main>
  );
}
