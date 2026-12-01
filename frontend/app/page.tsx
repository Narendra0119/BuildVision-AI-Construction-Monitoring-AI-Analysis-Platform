"use client";

import Link from "next/link";
import { FormEvent, useCallback, useEffect, useMemo, useState } from "react";
import {
  apiRequest,
  clearAccessToken,
  saveAccessToken,
} from "../lib/api";

type User = {
  id: number;
  email: string;
  full_name: string;
  is_active: boolean;
  roles: string[];
};

type Project = {
  id: number;
  name: string;
  description: string | null;
  created_by_id: number;
};

type Site = {
  id: number;
  project_id: number;
  name: string;
  location: string | null;
  created_by_id: number;
};

type DashboardData = {
  user: User;
  projects: Project[];
  sites: Site[];
  stats: DashboardStats;
};

type DashboardProgress = {
  project_id: number;
  project_name: string;
  actual_percent: string;
  progress_date: string;
};

type DashboardActivity = {
  id: string;
  event_type: string;
  actor_name: string;
  project_id: number;
  project_name: string;
  summary: string;
  occurred_at: string;
};

type DashboardStats = {
  total_projects: number;
  active_projects: number;
  total_sites: number;
  open_defects: number;
  high_priority_defects: number;
  overall_progress_percent: number | null;
  progress_projects: DashboardProgress[];
  recent_activity: DashboardActivity[];
};

function Icon({
  name,
  size = 20,
}: {
  name: string;
  size?: number;
}) {
  const paths: Record<string, React.ReactNode> = {
    grid: <><rect x="3" y="3" width="7" height="7" rx="1.5" /><rect x="14" y="3" width="7" height="7" rx="1.5" /><rect x="14" y="14" width="7" height="7" rx="1.5" /><rect x="3" y="14" width="7" height="7" rx="1.5" /></>,
    layers: <><path d="m12 3 9 5-9 5-9-5 9-5Z" /><path d="m3 12 9 5 9-5M3 16l9 5 9-5" /></>,
    map: <><path d="m3 6 6-3 6 3 6-3v15l-6 3-6-3-6 3V6Z" /><path d="M9 3v15m6-12v15" /></>,
    scan: <><path d="M4 8V5a1 1 0 0 1 1-1h3m8 0h3a1 1 0 0 1 1 1v3m0 8v3a1 1 0 0 1-1 1h-3m-8 0H5a1 1 0 0 1-1-1v-3" /><path d="M7 12h10" /></>,
    clipboard: <><rect x="5" y="4" width="14" height="17" rx="2" /><path d="M9 4.5V3h6v1.5M9 10h6m-6 4h6m-6 4h3" /></>,
    chart: <><path d="M3 3v18h18" /><path d="m7 14 4-4 4 3 6-7" /></>,
    users: <><path d="M16 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2m6-10a4 4 0 1 0 0-8 4 4 0 0 0 0 8Zm6-7.9a4 4 0 0 1 0 7.8M20 21v-2a4 4 0 0 0-3-3.87" /></>,
    settings: <><circle cx="12" cy="12" r="3" /><path d="m19.4 15 .1.1 1.4 1.1-1.4 2.4-1.7-.7a8 8 0 0 1-1.5.9L16 20.5h-3l-.3-1.8a8 8 0 0 1-1.6-.9l-1.7.7L8 16.1l1.4-1.1a7 7 0 0 1 0-1.9L8 12l1.4-2.4 1.7.7a8 8 0 0 1 1.6-.9L13 7.5h3l.3 1.9a8 8 0 0 1 1.5.9l1.7-.7 1.4 2.4-1.4 1.1a7 7 0 0 1-.1 1.9Z" transform="translate(-1 -2)" /></>,
    bell: <><path d="M18 8a6 6 0 0 0-12 0c0 7-3 7-3 9h18c0-2-3-2-3-9m-8 13h4" /></>,
    search: <><circle cx="11" cy="11" r="7" /><path d="m20 20-4-4" /></>,
    chevron: <path d="m9 18 6-6-6-6" />,
    arrow: <><path d="M7 17 17 7M7 7h10v10" /></>,
    menu: <><path d="M4 6h16M4 12h16M4 18h16" /></>,
    plus: <><path d="M12 5v14m-7-7h14" /></>,
    close: <><path d="m18 6-12 12M6 6l12 12" /></>,
    lock: <><rect x="4" y="10" width="16" height="11" rx="2" /><path d="M8 10V7a4 4 0 1 1 8 0v3" /></>,
    logout: <><path d="M10 17l5-5-5-5m5 5H3" /><path d="M12 3h7a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2h-7" /></>,
  };
  return (
    <svg
      aria-hidden="true"
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.7"
      strokeLinecap="round"
      strokeLinejoin="round"
    >
      {paths[name] ?? paths.grid}
    </svg>
  );
}

function Sidebar({
  open,
  onClose,
  user,
  onLogin,
  onLogout,
}: {
  open: boolean;
  onClose: () => void;
  user: User | null;
  onLogin: () => void;
  onLogout: () => void;
}) {
  const sections = [
    { title: "WORKSPACE", items: [{ label: "Overview", icon: "grid", active: true, href: "/" }, { label: "Projects", icon: "layers", href: "/projects" }, { label: "Sites", icon: "map" }, { label: "AI inspections", icon: "scan", badge: "NEW" }] },
    { title: "MANAGEMENT", items: [{ label: "Defects", icon: "clipboard" }, { label: "Reports", icon: "chart" }, { label: "Team", icon: "users" }, ...(user?.roles.includes("admin") ? [{ label: "API Integrations", icon: "settings" }] : [])] },
  ];
  return (
    <>
      {open && <button className="sidebar-backdrop" aria-label="Close navigation" onClick={onClose} />}
      <aside className={`sidebar ${open ? "sidebar-open" : ""}`}>
        <div className="brand">
          <div className="brand-mark"><span /><span /><span /><span /></div>
          <div className="brand-name">buildvision<span>AI</span></div>
          <button className="sidebar-close" aria-label="Close navigation" onClick={onClose}><Icon name="close" /></button>
        </div>
        <div className="workspace-switch">
          <div className="workspace-avatar">{user ? initials(user.full_name).slice(0, 1) : "B"}</div>
          <div className="workspace-copy"><strong>{user?.full_name ?? "BuildVision"}</strong><span>{user ? "Personal workspace" : "Sign in to connect"}</span></div>
          <span className="workspace-caret">⌄</span>
        </div>
        <nav className="sidebar-nav" aria-label="Main navigation">
          {sections.map((section) => (
            <div className="nav-section" key={section.title}>
              <p className="nav-heading">{section.title}</p>
              {section.items.map((item) => (
                <a className={`nav-item ${item.active ? "nav-active" : ""}`} href={item.label === "Defects" ? "/defects" : item.label === "Projects" ? "/projects" : item.label === "Overview" ? "/" : item.label === "API Integrations" ? "/admin/integrations" : "#"} key={item.label} onClick={item.label === "Defects" || item.label === "Projects" || item.label === "Overview" || item.label === "API Integrations" ? undefined : (event) => event.preventDefault()}>
                  <Icon name={item.icon} size={18} />
                  <span>{item.label}</span>
                  {item.badge && <span className="nav-badge">{item.badge}</span>}
                </a>
              ))}
            </div>
          ))}
          <div className="nav-section nav-bottom">
            <a className="nav-item" href="#" onClick={(event) => event.preventDefault()}><Icon name="settings" size={18} /><span>Settings</span></a>
          </div>
        </nav>
        <div className="sidebar-bottom">
          <div className="help-card">
            <div className="help-icon"><span>✦</span></div>
            <strong>Need a hand?</strong>
            <p>Our team is here to help you build better.</p>
            <a href="mailto:support@buildvision.ai">Visit help center <span>↗</span></a>
          </div>
          <button className="profile-button" onClick={user ? onLogout : onLogin}>
            <span className="profile-avatar">{user ? initials(user.full_name) : "BV"}</span>
            <span className="profile-copy"><strong>{user?.full_name ?? "Sign in"}</strong><span>{user?.email ?? "Connect your account"}</span></span>
            <Icon name={user ? "logout" : "lock"} size={16} />
          </button>
        </div>
      </aside>
    </>
  );
}

function initials(name: string) {
  return name
    .split(/\s+/)
    .slice(0, 2)
    .map((part) => part[0] ?? "")
    .join("")
    .toUpperCase();
}

function LoginModal({
  onClose,
  onSuccess,
}: {
  onClose: () => void;
  onSuccess: (token: string) => Promise<void>;
}) {
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [registering, setRegistering] = useState(false);
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setSubmitting(true);
    try {
      if (registering) {
        await apiRequest<User>("/auth/register", {
          method: "POST",
          body: JSON.stringify({ email, full_name: fullName, password }),
        });
      }
      const body = await apiRequest<{ access_token: string }>("/auth/login", {
        method: "POST",
        body: JSON.stringify({ email, password }),
      });
      await onSuccess(body.access_token);
      onClose();
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : "Unable to connect to the API.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="modal-backdrop" role="presentation" onMouseDown={(event) => { if (event.target === event.currentTarget) onClose(); }}>
      <section className="login-modal" role="dialog" aria-modal="true" aria-labelledby="login-title">
        <button className="modal-close" aria-label="Close" onClick={onClose}><Icon name="close" /></button>
        <div className="modal-icon"><Icon name="lock" size={21} /></div>
        <p className="eyebrow">LIVE WORKSPACE</p>
        <h2 id="login-title">{registering ? "Create your account" : "Connect your account"}</h2>
        <p className="modal-description">{registering ? "Create a member account to get started with BuildVision." : "Sign in to load your projects and construction sites from the BuildVision API."}</p>
        <form onSubmit={submit}>
          {registering && <>
            <label htmlFor="full-name">Full name</label>
            <input id="full-name" autoComplete="name" required maxLength={120} value={fullName} onChange={(event) => setFullName(event.target.value)} placeholder="Your name" />
          </>}
          <label htmlFor="email">Email address</label>
          <input id="email" type="email" autoComplete="email" required value={email} onChange={(event) => setEmail(event.target.value)} placeholder="you@company.com" />
          <label htmlFor="password">Password</label>
          <input id="password" type="password" autoComplete={registering ? "new-password" : "current-password"} minLength={registering ? 8 : undefined} required value={password} onChange={(event) => setPassword(event.target.value)} placeholder={registering ? "At least 8 characters" : "Enter your password"} />
          {error && <p className="form-error" role="alert">{error}</p>}
          <button className="button-primary login-submit" type="submit" disabled={submitting}>{submitting ? registering ? "Creating account…" : "Connecting…" : registering ? "Create account" : "Connect workspace"} <Icon name="arrow" size={16} /></button>
        </form>
        <button className="login-mode-toggle" type="button" onClick={() => { setRegistering((current) => !current); setError(""); }}>{registering ? "Already registered? Sign in" : "New to BuildVision? Create an account"}</button>
        <p className="login-footnote">Your access token is stored in this browser only.</p>
      </section>
    </div>
  );
}

function CreateProjectModal({
  onClose,
  onCreate,
}: {
  onClose: () => void;
  onCreate: (name: string, description: string) => Promise<void>;
}) {
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setSubmitting(true);
    try {
      await onCreate(name.trim(), description.trim());
      onClose();
    } catch (requestError) {
      setError(
        requestError instanceof Error
          ? requestError.message
          : "Unable to create the project.",
      );
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div
      className="modal-backdrop"
      role="presentation"
      onMouseDown={(event) => {
        if (event.target === event.currentTarget && !submitting) onClose();
      }}
    >
      <section
        className="login-modal"
        role="dialog"
        aria-modal="true"
        aria-labelledby="create-project-title"
      >
        <button
          className="modal-close"
          aria-label="Close"
          onClick={onClose}
          disabled={submitting}
        >
          <Icon name="close" />
        </button>
        <div className="modal-icon"><Icon name="layers" size={21} /></div>
        <p className="eyebrow">PROJECT WORKSPACE</p>
        <h2 id="create-project-title">Create a project</h2>
        <p className="modal-description">
          Add a project to your BuildVision workspace.
        </p>
        <form onSubmit={submit}>
          <label htmlFor="project-name">Project name</label>
          <input
            id="project-name"
            autoFocus
            maxLength={160}
            required
            value={name}
            onChange={(event) => setName(event.target.value)}
            placeholder="e.g. Riverside Residences"
          />
          <label htmlFor="project-description">Description <span>(optional)</span></label>
          <textarea
            id="project-description"
            maxLength={4000}
            rows={3}
            value={description}
            onChange={(event) => setDescription(event.target.value)}
            placeholder="A short overview of the project"
          />
          {error && <p className="form-error" role="alert">{error}</p>}
          <button
            className="button-primary login-submit"
            type="submit"
            disabled={submitting || !name.trim()}
          >
            {submitting ? "Creating…" : "Create project"}
            <Icon name="arrow" size={16} />
          </button>
        </form>
      </section>
    </div>
  );
}

function ProgressChart({ projects }: { projects: DashboardProgress[] }) {
  const barColors = ["mint", "blue", "orange", "purple"];
  if (projects.length === 0) {
    return <p className="dashboard-empty-state">No saved progress reports yet.</p>;
  }
  return (
    <div className="chart-area">
      <div className="chart-y-labels"><span>100%</span><span>75%</span><span>50%</span><span>25%</span><span>0%</span></div>
      <div className="chart-plot">
        <div className="chart-grid"><i /><i /><i /><i /><i /></div>
        <div className="chart-bars">
          {projects.map((project, index) => {
            const value = Number(project.actual_percent);
            return <div className="chart-bar-group" key={project.project_id}>
              <div className="chart-bar-track"><div className={`chart-bar bar-${barColors[index % barColors.length]}`} style={{ height: `${value}%` }}><span>{value}%</span></div></div>
              <span className="chart-x-label">{project.project_name.split(" ").slice(0, 2).join(" ")}</span>
            </div>
          })}
        </div>
      </div>
    </div>
  );
}

function Dashboard() {
  const [token, setToken] = useState<string | null>(null);
  const [data, setData] = useState<DashboardData | null>(null);
  const [apiError, setApiError] = useState("");
  const [loading, setLoading] = useState(false);
  const [loginOpen, setLoginOpen] = useState(false);
  const [createProjectOpen, setCreateProjectOpen] = useState(false);
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [todayLabel, setTodayLabel] = useState("");
  const [greeting, setGreeting] = useState("Hello");

  const loadData = useCallback(async (accessToken: string) => {
    setLoading(true);
    setApiError("");
    try {
      const [user, projects, stats] = await Promise.all([
        apiRequest<User>("/auth/me", {}, accessToken),
        apiRequest<Project[]>("/projects", {}, accessToken),
        apiRequest<DashboardStats>("/dashboard/stats", {}, accessToken),
      ]);
      const siteGroups = await Promise.all(
        projects.map(async (project) => apiRequest<Site[]>(`/projects/${project.id}/sites`, {}, accessToken)),
      );
      setData({ user, projects, sites: siteGroups.flat(), stats });
      setToken(accessToken);
      saveAccessToken(accessToken);
    } catch (requestError) {
      setData(null);
      setToken(null);
      clearAccessToken();
      setApiError(requestError instanceof Error ? requestError.message : "Unable to load dashboard data.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    const storedToken = window.localStorage.getItem("buildvision_access_token");
    if (storedToken) void loadData(storedToken);
  }, [loadData]);

  useEffect(() => {
    const now = new Date();
    setTodayLabel(
      new Intl.DateTimeFormat("en-US", {
        weekday: "long",
        month: "long",
        day: "numeric",
        year: "numeric",
      }).format(now).toUpperCase(),
    );
    setGreeting(
      now.getHours() < 12
        ? "Good morning"
        : now.getHours() < 18
          ? "Good afternoon"
          : "Good evening",
    );
  }, []);

  async function createProject(name: string, description: string) {
    if (!token) {
      throw new Error("Connect your account before creating a project.");
    }
    await apiRequest<Project>("/projects", {
      method: "POST",
      body: JSON.stringify({ name, description: description || null }),
    }, token);
    await loadData(token);
  }

  const siteCounts = useMemo(() => {
    const counts = new Map<number, number>();
    data?.sites.forEach((site) => counts.set(site.project_id, (counts.get(site.project_id) ?? 0) + 1));
    return counts;
  }, [data]);

  return (
    <div className="app-shell">
      <Sidebar open={sidebarOpen} onClose={() => setSidebarOpen(false)} user={data?.user ?? null} onLogin={() => setLoginOpen(true)} onLogout={() => { clearAccessToken(); setToken(null); setData(null); setApiError(""); }} />
      <main className="main-panel">
        <header className="topbar">
          <div className="topbar-left">
            <button className="mobile-menu" aria-label="Open navigation" onClick={() => setSidebarOpen(true)}><Icon name="menu" /></button>
            <div className="breadcrumb"><span>Workspace</span><Icon name="chevron" size={14} /><strong>Overview</strong></div>
          </div>
          <div className="topbar-right">
            <button className="icon-button search-button" aria-label="Search"><Icon name="search" /></button>
            <button className="icon-button notification-button" aria-label="Notifications"><Icon name="bell" /><i /></button>
            <span className="topbar-divider" />
            {data ? (
              <div className="top-profile"><span className="profile-avatar">{initials(data.user.full_name)}</span><div><strong>{data.user.full_name}</strong><span>{data.user.roles.includes("admin") ? "Administrator" : "Member"}</span></div><span className="workspace-caret">⌄</span></div>
            ) : (
              <button className="button-primary connect-button" onClick={() => setLoginOpen(true)}><Icon name="plus" size={16} /> Connect API</button>
            )}
          </div>
        </header>

        <div className="dashboard-content">
          <div className="page-heading">
            <div>
              <div className="greeting-line"><span className="eyebrow">{todayLabel}</span><span className={`connection-pill ${data ? "connected" : ""}`}><i />{data ? "LIVE DATA" : "NOT CONNECTED"}</span></div>
              <h1>{greeting}{data ? `, ${data.user.full_name.split(" ")[0]}` : ""} <span className="wave">✳</span></h1>
              <p>Here&apos;s what&apos;s happening across your construction portfolio.</p>
            </div>
            <div className="heading-actions">
              <button className="button-secondary" onClick={() => { if (token) void loadData(token); else setLoginOpen(true); }} disabled={loading}><span className={loading ? "refresh-spin" : ""}>↻</span> {loading ? "Refreshing…" : "Refresh"}</button>
              <button className="button-primary" onClick={() => data ? setCreateProjectOpen(true) : setLoginOpen(true)}><Icon name="plus" size={17} /> New project</button>
            </div>
          </div>

          {!data && <div className="demo-banner"><span className="demo-banner-icon">i</span><p><strong>No live workspace data loaded.</strong> Sign in or create an account to view records from the API. No sample project or performance data is displayed.</p><button onClick={() => setLoginOpen(true)}>Connect API <Icon name="arrow" size={14} /></button></div>}
          {apiError && <div className="api-error" role="alert"><strong>Couldn’t load live data.</strong> {apiError} <button onClick={() => setLoginOpen(true)}>Reconnect</button></div>}

          <section className="stats-grid" aria-label="Portfolio metrics">
            <article className="stat-card">
              <div className="stat-top"><span className="stat-label">Total projects</span><span className="stat-icon icon-lilac"><Icon name="layers" size={18} /></span></div>
              <div className="stat-value">{data ? data.stats.total_projects : "—"}</div>
              <div className="stat-foot"><span>{data ? `${data.stats.active_projects} active` : "Sign in to load"}</span><span className={`source-tag ${data ? "source-live" : ""}`}>{data ? "API" : "—"}</span></div>
            </article>
            <article className="stat-card">
              <div className="stat-top"><span className="stat-label">Construction sites</span><span className="stat-icon icon-mint"><Icon name="map" size={18} /></span></div>
              <div className="stat-value">{data ? data.stats.total_sites : "—"}</div>
              <div className="stat-foot"><span>{data ? "Across accessible projects" : "Sign in to load"}</span><span className={`source-tag ${data ? "source-live" : ""}`}>{data ? "API" : "—"}</span></div>
            </article>
            <article className="stat-card">
              <div className="stat-top"><span className="stat-label">Overall progress</span><span className="stat-icon icon-blue"><Icon name="chart" size={18} /></span></div>
              <div className="stat-value">{data?.stats.overall_progress_percent == null ? "—" : `${data.stats.overall_progress_percent.toFixed(1)}%`}</div>
              <div className="stat-foot"><span>{data ? "Average latest reported progress" : "Sign in to load"}</span><span className={`source-tag ${data ? "source-live" : ""}`}>{data ? "API" : "—"}</span></div>
            </article>
            <article className="stat-card">
              <div className="stat-top"><span className="stat-label">Open defects</span><span className="stat-icon icon-amber"><Icon name="clipboard" size={18} /></span></div>
              <div className="stat-value">{data ? data.stats.open_defects : "—"}</div>
              <div className="stat-foot"><span>{data ? `${data.stats.high_priority_defects} high priority` : "Sign in to load"}</span><span className={`source-tag ${data ? "source-live" : ""}`}>{data ? "API" : "—"}</span></div>
            </article>
          </section>

          <section className="dashboard-grid">
            <article className="panel progress-panel">
              <div className="panel-heading">
                <div><div className="panel-title-row"><h2>Project progress</h2>{data && <span className="source-tag source-live">API</span>}</div><p>Latest saved progress report for each project</p></div>
              </div>
              <ProgressChart projects={data?.stats.progress_projects ?? []} />
            </article>
            <article className="panel activity-panel">
              <div className="panel-heading">
                <div><div className="panel-title-row"><h2>Recent activity</h2>{data && <span className="source-tag source-live">API</span>}</div><p>Saved progress reports and defect history</p></div>
              </div>
              <div className="activity-list">
                {data?.stats.recent_activity.map((item, index) => (
                  <div className="activity-item" key={item.id}>
                    <span className={`activity-avatar avatar-${["peach", "lavender", "mint"][index % 3]}`}>{initials(item.actor_name)}</span>
                    <div className="activity-copy"><p><strong>{item.actor_name}</strong> {item.summary}</p><span>{item.project_name}</span></div>
                    <time>{new Date(item.occurred_at).toLocaleString()}</time>
                  </div>
                ))}
              </div>
              {data && data.stats.recent_activity.length === 0 && <p className="dashboard-empty-state">No saved activity yet.</p>}
            </article>
          </section>

          <section className="panel projects-panel">
            <div className="panel-heading projects-heading">
              <div><div className="panel-title-row"><h2>Projects</h2>{data && <span className="source-tag source-live">LIVE</span>}</div><p>{data ? "Projects connected to your workspace" : "Sign in to view your projects"}</p></div>
              <button className="view-all" onClick={() => { if (!data) setLoginOpen(true); }}>View all projects <Icon name="arrow" size={14} /></button>
            </div>
            {!data ? (
              <div className="empty-projects"><div className="empty-icon"><Icon name="layers" /></div><strong>Workspace not connected</strong><span>Sign in to load projects and sites from the API.</span></div>
            ) : data.projects.length === 0 ? (
              <div className="empty-projects"><div className="empty-icon"><Icon name="layers" /></div><strong>No projects yet</strong><span>Create your first project in the BuildVision API to see it here.</span></div>
            ) : (
              <div className="table-scroll"><table><thead><tr><th>PROJECT NAME</th><th>DESCRIPTION</th><th>SITES</th><th>PROGRESS</th><th /></tr></thead><tbody>
                {data.projects.map((project, index) => (
                  <tr key={project.id}><td><span className={`project-marker marker-${index % 4}`} /><a className="project-progress-link" href={`/projects/${project.id}/progress`}>{project.name}</a></td><td className="table-muted">{project.description || "—"}</td><td><span className="site-pill">{siteCounts.get(project.id) ?? 0} sites</span></td><td><span className="table-muted">{data.stats.progress_projects.find((item) => item.project_id === project.id)?.actual_percent ?? "—"}{data.stats.progress_projects.some((item) => item.project_id === project.id) ? "%" : ""}</span></td><td><Link className="row-menu" href={`/projects/${project.id}/media`} aria-label={`Open ${project.name} media`}>›</Link></td></tr>
                ))}
              </tbody></table></div>
            )}
            <div className="table-footer">{data ? `Showing ${data.projects.length} project${data.projects.length === 1 ? "" : "s"}` : "No database records shown"}<span>{data ? `${data.stats.total_sites} site${data.stats.total_sites === 1 ? "" : "s"}` : "—"}</span></div>
          </section>
          <footer className="dashboard-footer"><span>© 2026 BuildVision AI</span><span>Building smarter, together <b>✳</b></span></footer>
        </div>
      </main>
      {loginOpen && <LoginModal onClose={() => setLoginOpen(false)} onSuccess={loadData} />}
      {createProjectOpen && <CreateProjectModal onClose={() => setCreateProjectOpen(false)} onCreate={createProject} />}
    </div>
  );
}

export default function Home() {
  return <Dashboard />;
}
