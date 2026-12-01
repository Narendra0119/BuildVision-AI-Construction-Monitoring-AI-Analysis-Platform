"use client";

import Link from "next/link";
import { FormEvent, useCallback, useEffect, useState } from "react";
import { apiRequest, getAccessToken } from "../../../lib/api";

type IntegrationStatus = "connected" | "failed" | "not_connected";

type Integration = {
  integration_key: string;
  display_name: string;
  description: string;
  api_url: string | null;
  status: IntegrationStatus;
  settings: Record<string, string | number | boolean>;
  last_tested_at: string | null;
  last_error: string | null;
  updated_at: string | null;
};

type User = {
  full_name: string;
  email: string;
  roles: string[];
};

type IntegrationPayload = {
  api_url: string;
  api_key: string;
  api_secret?: string;
  settings: Record<string, string | number | boolean>;
};

type Props = {
  integrations: Integration[];
  initialIntegration: Integration | null;
  onClose: () => void;
  onSaved: (integration: Integration) => void;
  token: string;
};

const initialSettings = '{\n  "api_key_header": "Authorization",\n  "api_key_scheme": "Bearer"\n}';

function StatusBadge({ status }: { status: IntegrationStatus }) {
  const label = status === "not_connected"
    ? "Not connected"
    : status === "connected"
      ? "Connected"
      : "Failed";
  return <span className={`integration-status status-${status}`}><i />{label}</span>;
}

function IntegrationModal({
  integrations,
  initialIntegration,
  onClose,
  onSaved,
  token,
}: Props) {
  const [integrationKey, setIntegrationKey] = useState(
    initialIntegration?.integration_key ?? integrations[0]?.integration_key ?? "",
  );
  const integration = integrations.find((item) => item.integration_key === integrationKey);
  const [apiUrl, setApiUrl] = useState(initialIntegration?.api_url ?? "");
  const [apiKey, setApiKey] = useState("");
  const [apiSecret, setApiSecret] = useState("");
  const [settingsText, setSettingsText] = useState(
    initialIntegration
      ? JSON.stringify(initialIntegration.settings, null, 2)
      : initialSettings,
  );
  let cloudName = "";
  try {
    const parsedSettings: unknown = JSON.parse(settingsText || "{}");
    if (parsedSettings && typeof parsedSettings === "object" && "cloud_name" in parsedSettings) {
      cloudName = String(parsedSettings.cloud_name ?? "");
    }
  } catch {
    cloudName = "";
  }
  const [testResult, setTestResult] = useState<{ status: "connected" | "failed"; message: string } | null>(null);
  const [error, setError] = useState("");
  const [testing, setTesting] = useState(false);
  const [saving, setSaving] = useState(false);

  function selectIntegration(key: string) {
    setIntegrationKey(key);
    const selected = integrations.find((item) => item.integration_key === key);
    setApiUrl(selected?.api_url ?? "");
    setSettingsText(selected ? JSON.stringify(selected.settings, null, 2) : initialSettings);
    setApiKey("");
    setApiSecret("");
    setTestResult(null);
    setError("");
  }

  function getPayload(): IntegrationPayload {
    let parsedSettings: unknown;
    try {
      parsedSettings = JSON.parse(settingsText || "{}");
    } catch {
      throw new Error("Settings must be valid JSON.");
    }
    if (
      parsedSettings === null ||
      typeof parsedSettings !== "object" ||
      Array.isArray(parsedSettings) ||
      Object.values(parsedSettings).some((value) => (
        value === null ||
        typeof value === "object" ||
        !["string", "number", "boolean"].includes(typeof value)
      ))
    ) {
      throw new Error("Settings must be a JSON object with simple values.");
    }
    const payload: IntegrationPayload = {
      api_url: apiUrl.trim(),
      api_key: apiKey,
      settings: parsedSettings as Record<string, string | number | boolean>,
    };
    if (integrationKey === "cloudinary" && apiSecret) payload.api_secret = apiSecret;
    return payload;
  }

  async function testConnection() {
    setError("");
    setTestResult(null);
    let payload: IntegrationPayload;
    try {
      payload = getPayload();
      if (!payload.api_key.trim()) throw new Error("Enter the API key before testing.");
      if (integrationKey === "cloudinary" && !apiSecret.trim()) {
        throw new Error("Cloudinary also requires an API secret.");
      }
      if (integrationKey === "cloudinary" && !String(payload.settings.cloud_name ?? "").trim()) {
        throw new Error("Enter your Cloudinary cloud name.");
      }
    } catch (validationError) {
      setError(validationError instanceof Error ? validationError.message : "Check the integration settings.");
      return;
    }

    setTesting(true);
    try {
      const result = await apiRequest<{ status: "connected" | "failed"; message: string }>(
        `/admin/integrations/${integrationKey}/test`,
        { method: "POST", body: JSON.stringify(payload) },
        token,
      );
      setTestResult(result);
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : "Unable to test the connection.");
    } finally {
      setTesting(false);
    }
  }

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    let payload: IntegrationPayload;
    try {
      payload = getPayload();
      if (!payload.api_key.trim()) throw new Error("Enter the API key before connecting.");
      if (integrationKey === "cloudinary" && !apiSecret.trim()) {
        throw new Error("Cloudinary also requires an API secret.");
      }
      if (integrationKey === "cloudinary" && !String(payload.settings.cloud_name ?? "").trim()) {
        throw new Error("Enter your Cloudinary cloud name.");
      }
    } catch (validationError) {
      setError(validationError instanceof Error ? validationError.message : "Check the integration settings.");
      return;
    }

    setSaving(true);
    try {
      const saved = await apiRequest<Integration>(
        `/admin/integrations/${integrationKey}`,
        { method: "PUT", body: JSON.stringify(payload) },
        token,
      );
      onSaved(saved);
      if (saved.status === "connected") onClose();
      else setError(saved.last_error ?? "The API connection could not be validated.");
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : "Unable to save the integration.");
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="modal-backdrop" role="presentation" onMouseDown={(event) => {
      if (event.target === event.currentTarget && !saving && !testing) onClose();
    }}>
      <section className="login-modal integration-modal" role="dialog" aria-modal="true" aria-labelledby="integration-modal-title">
        <button className="modal-close" type="button" aria-label="Close" onClick={onClose}><span aria-hidden="true">×</span></button>
        <div className="modal-icon"><IntegrationMark integrationKey={integrationKey} /></div>
        <p className="eyebrow">API INTEGRATION</p>
        <h2 id="integration-modal-title">{initialIntegration?.status === "connected" ? "Reconnect integration" : "Connect an API"}</h2>
        <p className="modal-description">Configure a secure connection. Credentials are encrypted by the backend and never returned to the dashboard.</p>
        <form className="integration-form" onSubmit={save}>
          <label htmlFor="integration-choice">Integration</label>
          <select
            id="integration-choice"
            value={integrationKey}
            disabled={Boolean(initialIntegration)}
            onChange={(event) => selectIntegration(event.target.value)}
          >
            {integrations.map((item) => <option value={item.integration_key} key={item.integration_key}>{item.display_name}</option>)}
          </select>

          <label htmlFor="integration-url">API URL</label>
          <input
            id="integration-url"
            type="url"
            autoComplete="url"
            placeholder="https://api.example.com/v1/health"
            required
            value={apiUrl}
            onChange={(event) => { setApiUrl(event.target.value); setTestResult(null); }}
          />

          <label htmlFor="integration-api-key">API key</label>
          <input
            id="integration-api-key"
            type="password"
            autoComplete="new-password"
            required
            placeholder="Enter your API key"
            value={apiKey}
            onChange={(event) => { setApiKey(event.target.value); setTestResult(null); }}
          />
          {integrationKey === "cloudinary" && <>
            <label htmlFor="integration-api-secret">API secret</label>
            <input
              id="integration-api-secret"
              type="password"
              autoComplete="new-password"
              required
              placeholder="Enter your Cloudinary API secret"
              value={apiSecret}
              onChange={(event) => { setApiSecret(event.target.value); setTestResult(null); }}
            />
            <label htmlFor="integration-cloud-name">Cloud name</label>
            <input
              id="integration-cloud-name"
              autoComplete="off"
              placeholder="Your Cloudinary cloud name"
              required
              value={cloudName}
              onChange={(event) => {
                let current: Record<string, string | number | boolean> = {};
                try { current = JSON.parse(settingsText || "{}"); } catch { /* Preserve invalid JSON for the validation message. */ }
                current.cloud_name = event.target.value;
                setSettingsText(JSON.stringify(current, null, 2));
              }}
            />
          </>}

          <label htmlFor="integration-settings">Required settings <span>(JSON)</span></label>
          <textarea
            id="integration-settings"
            rows={4}
            spellCheck={false}
            value={settingsText}
            onChange={(event) => setSettingsText(event.target.value)}
            placeholder={'{\n  "api_key_header": "X-API-Key",\n  "api_key_scheme": "none"\n}'}
          />
          <p className="integration-hint">Use only non-secret settings. For a custom API-key header, set <code>api_key_header</code> and use <code>api_key_scheme: &quot;none&quot;</code>.</p>

          {testResult && <p className={`connection-feedback feedback-${testResult.status}`} role="status">{testResult.message}</p>}
          {error && <p className="form-error" role="alert">{error}</p>}

          <div className="integration-modal-actions">
            <button className="button-secondary" type="button" disabled={testing || saving} onClick={() => void testConnection()}>
              {testing ? "Testing…" : "Test connection"}
            </button>
            <button className="button-primary" type="submit" disabled={saving || testing}>
              {saving ? "Validating…" : "Save & connect"}
            </button>
          </div>
        </form>
        <p className="login-footnote">Connection status changes to Connected only after the backend validates this endpoint.</p>
      </section>
    </div>
  );
}

function IntegrationMark({ integrationKey }: { integrationKey: string }) {
  const marks: Record<string, string> = {
    "ai-vision": "AI",
    cloudinary: "CL",
    "bim-ifc": "BIM",
    drone: "DR",
    email: "@",
  };
  return <span className={`integration-mark mark-${integrationKey}`}>{marks[integrationKey] ?? "API"}</span>;
}

function IntegrationCard({
  integration,
  busy,
  onConnect,
  onDisconnect,
}: {
  integration: Integration;
  busy: boolean;
  onConnect: () => void;
  onDisconnect: () => void;
}) {
  const date = integration.last_tested_at
    ? new Intl.DateTimeFormat("en", { dateStyle: "medium", timeStyle: "short" }).format(new Date(integration.last_tested_at))
    : "Never tested";
  return (
    <article className="integration-card">
      <div className="integration-card-top">
        <IntegrationMark integrationKey={integration.integration_key} />
        <StatusBadge status={integration.status} />
      </div>
      <h2>{integration.display_name}</h2>
      <p className="integration-description">{integration.description}</p>
      <div className="integration-card-meta">
        {integration.api_url
          ? <span className="integration-endpoint" title={integration.api_url}>{integration.api_url}</span>
          : <span className="integration-endpoint integration-unconfigured">No endpoint configured</span>}
        <span>Last validated <time>{date}</time></span>
      </div>
      {integration.status === "failed" && integration.last_error && <p className="integration-card-error">{integration.last_error}</p>}
      <div className="integration-card-actions">
        <button className="button-primary" type="button" onClick={onConnect}>
          {integration.status === "not_connected" ? "Connect API" : "Reconnect"}
        </button>
        {integration.status !== "not_connected" && (
          <button className="button-secondary" type="button" disabled={busy} onClick={onDisconnect}>
            {busy ? "Disconnecting…" : "Disconnect"}
          </button>
        )}
      </div>
    </article>
  );
}

export default function ApiIntegrationsPage() {
  const [token, setToken] = useState<string | null>(null);
  const [user, setUser] = useState<User | null>(null);
  const [integrations, setIntegrations] = useState<Integration[]>([]);
  const [selected, setSelected] = useState<Integration | null | undefined>(undefined);
  const [busyKey, setBusyKey] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);

  const loadIntegrations = useCallback(async (accessToken: string) => {
    const [currentUser, items] = await Promise.all([
      apiRequest<User>("/auth/me", {}, accessToken),
      apiRequest<Integration[]>("/admin/integrations", {}, accessToken),
    ]);
    setUser(currentUser);
    setIntegrations(items);
    setToken(accessToken);
  }, []);

  useEffect(() => {
    const accessToken = getAccessToken();
    if (!accessToken) {
      setLoading(false);
      return;
    }
    void loadIntegrations(accessToken)
      .catch((requestError: unknown) => setError(
        requestError instanceof Error ? requestError.message : "Unable to load integrations.",
      ))
      .finally(() => setLoading(false));
  }, [loadIntegrations]);

  async function disconnect(integration: Integration) {
    if (!token || !window.confirm(`Disconnect ${integration.display_name}?`)) return;
    setBusyKey(integration.integration_key);
    setError("");
    try {
      const updated = await apiRequest<Integration>(
        `/admin/integrations/${integration.integration_key}/disconnect`,
        { method: "POST" },
        token,
      );
      setIntegrations((current) => current.map((item) => item.integration_key === updated.integration_key ? updated : item));
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : "Unable to disconnect the integration.");
    } finally {
      setBusyKey("");
    }
  }

  function updateIntegration(updated: Integration) {
    setIntegrations((current) => current.map((item) => item.integration_key === updated.integration_key ? updated : item));
  }

  const connectedCount = integrations.filter((item) => item.status === "connected").length;
  const failedCount = integrations.filter((item) => item.status === "failed").length;

  return (
    <div className="integration-page">
      <header className="integration-topbar">
        <Link className="integration-brand" href="/">
          <span className="integration-brand-mark"><i /><i /><i /><i /></span>
          <strong>buildvision<span>AI</span></strong>
        </Link>
        <nav aria-label="Dashboard navigation">
          <Link href="/">Overview</Link>
          <Link href="/projects">Projects</Link>
          <span aria-current="page">API Integrations</span>
        </nav>
        <div className="integration-user">
          <span className="integration-user-avatar">{user?.full_name.slice(0, 1).toUpperCase() ?? "A"}</span>
          <span>{user?.full_name ?? "Admin"}</span>
        </div>
      </header>

      <main className="integration-content">
        <div className="integration-breadcrumb"><Link href="/">Dashboard</Link><span>/</span><strong>API Integrations</strong></div>
        <section className="integration-heading">
          <div>
            <p className="eyebrow">ADMINISTRATION</p>
            <h1>API Integrations</h1>
            <p>Manage the services connected to your BuildVision workspace.</p>
          </div>
          <button className="button-primary integration-connect-button" type="button" disabled={!user?.roles.includes("admin")} onClick={() => setSelected(null)}>
            <span aria-hidden="true">+</span> Connect API
          </button>
        </section>

        {!loading && !token && (
          <div className="integration-alert" role="alert">
            Sign in as an administrator to manage integrations. <Link href="/">Go to the dashboard</Link>
          </div>
        )}
        {user && !user.roles.includes("admin") && (
          <div className="integration-alert" role="alert">This page is available to administrators only.</div>
        )}
        {error && <div className="integration-alert" role="alert">{error}</div>}

        {user?.roles.includes("admin") && <>
          <section className="integration-summary" aria-label="Integration summary">
            <div><span className="summary-indicator indicator-connected" /><strong>{connectedCount}</strong><span>Connected</span></div>
            <div><span className="summary-indicator indicator-failed" /><strong>{failedCount}</strong><span>Failed</span></div>
            <div><span className="summary-indicator indicator-total" /><strong>{integrations.length - connectedCount - failedCount}</strong><span>Not connected</span></div>
          </section>
          <div className="integration-section-heading">
            <div><h2>Available integrations</h2><p>Connect an API to enable its capabilities across your workspace.</p></div>
            <span>{integrations.length} integrations</span>
          </div>
          {loading
            ? <div className="integration-loading">Loading integrations…</div>
            : <section className="integration-grid" aria-label="Available integrations">
              {integrations.map((integration) => (
                <IntegrationCard
                  key={integration.integration_key}
                  integration={integration}
                  busy={busyKey === integration.integration_key}
                  onConnect={() => setSelected(integration)}
                  onDisconnect={() => void disconnect(integration)}
                />
              ))}
            </section>}
          <footer className="integration-footer"><span>Integration credentials are encrypted and stored securely by the backend.</span><span>BuildVision AI <b>◆</b></span></footer>
        </>}
      </main>

      {selected !== undefined && token && user?.roles.includes("admin") && (
        <IntegrationModal
          integrations={integrations}
          initialIntegration={selected}
          token={token}
          onClose={() => setSelected(undefined)}
          onSaved={updateIntegration}
        />
      )}
    </div>
  );
}
