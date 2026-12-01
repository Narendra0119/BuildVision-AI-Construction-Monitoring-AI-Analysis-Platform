"use client";

import Link from "next/link";
import { FormEvent, useCallback, useEffect, useRef, useState } from "react";
import { useParams } from "next/navigation";
import { API_BASE_URL, apiRequest, getAccessToken } from "../../../../lib/api";
const IMAGE_MAX_BYTES = 10 * 1024 * 1024;
const VIDEO_MAX_BYTES = 100 * 1024 * 1024;
const ACCEPTED_TYPES = [
  "image/jpeg",
  "image/png",
  "image/webp",
  "video/mp4",
  "video/quicktime",
  "video/webm",
].join(",");

type Project = { id: number; name: string };
type Site = { id: number; name: string; location: string | null };
type ProjectMedia = {
  id: number;
  project_id: number;
  site_id: number;
  site: { id: number; name: string };
  uploaded_by_id: number;
  uploader: { id: number; full_name: string };
  original_filename: string;
  mime_type: string;
  resource_type: "image" | "video";
  file_size: number;
  width: number | null;
  height: number | null;
  duration_seconds: number | null;
  uploaded_at: string;
};

function formatBytes(bytes: number) {
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(0)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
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

function responseError(response: Response, body: unknown) {
  const detail =
    typeof body === "object" &&
    body !== null &&
    "detail" in body &&
    typeof body.detail === "string"
      ? body.detail
      : response.statusText || "The media request failed.";
  return `${response.status}: ${detail}`;
}

export default function ProjectMediaPage() {
  const params = useParams<{ projectId: string }>();
  const projectId = Number(params.projectId);
  const [token, setToken] = useState<string | null>(null);
  const [project, setProject] = useState<Project | null>(null);
  const [sites, setSites] = useState<Site[]>([]);
  const [media, setMedia] = useState<ProjectMedia[]>([]);
  const [selectedSiteId, setSelectedSiteId] = useState("");
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [loading, setLoading] = useState(true);
  const [uploading, setUploading] = useState(false);
  const [uploadProgress, setUploadProgress] = useState(0);
  const [uploadStatus, setUploadStatus] = useState("");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [previewUrls, setPreviewUrls] = useState<Record<number, string>>({});
  const [previewLoading, setPreviewLoading] = useState<Record<number, boolean>>(
    {},
  );
  const [previewErrors, setPreviewErrors] = useState<Record<number, string>>(
    {},
  );
  const inputRef = useRef<HTMLInputElement>(null);
  const objectUrls = useRef<string[]>([]);

  const loadData = useCallback(
    async (accessToken: string) => {
      setLoading(true);
      setError("");
      try {
        const [projectData, siteData, mediaData] = await Promise.all([
          apiRequest<Project>(`/projects/${projectId}`, {}, accessToken),
          apiRequest<Site[]>(`/projects/${projectId}/sites`, {}, accessToken),
          apiRequest<ProjectMedia[]>(`/projects/${projectId}/media`, {}, accessToken),
        ]);
        setProject(projectData);
        setSites(siteData);
        setMedia(mediaData);
        setSelectedSiteId((current) =>
          current && siteData.some((site) => String(site.id) === current)
            ? current
            : String(siteData[0]?.id ?? ""),
        );
        setToken(accessToken);
      } catch (loadError) {
        setError(
          loadError instanceof Error
            ? loadError.message
            : "Unable to load project media.",
        );
      } finally {
        setLoading(false);
      }
    },
    [projectId],
  );

  useEffect(() => {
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
  }, [loadData, projectId]);

  useEffect(
    () => () => {
      objectUrls.current.forEach((url) => URL.revokeObjectURL(url));
    },
    [],
  );

  function chooseFile(file: File | null) {
    setError("");
    setNotice("");
    if (!file) {
      setSelectedFile(null);
      return;
    }
    const maximumSize = file.type.startsWith("image/")
      ? IMAGE_MAX_BYTES
      : VIDEO_MAX_BYTES;
    if (file.size > maximumSize) {
      setSelectedFile(null);
      if (inputRef.current) inputRef.current.value = "";
      setError(
        `File exceeds the ${maximumSize / (1024 * 1024)} MB ${file.type.startsWith("image/") ? "image" : "video"} limit.`,
      );
      return;
    }
    if (!ACCEPTED_TYPES.split(",").includes(file.type)) {
      setSelectedFile(null);
      if (inputRef.current) inputRef.current.value = "";
      setError("Choose a JPEG, PNG, WebP, MP4, MOV, or WebM file.");
      return;
    }
    setSelectedFile(file);
  }

  function submitUpload(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!token || !selectedFile || !selectedSiteId || uploading) return;

    setError("");
    setNotice("");
    setUploading(true);
    setUploadProgress(0);
    setUploadStatus("Uploading to BuildVision…");

    const formData = new FormData();
    formData.append("file", selectedFile);
    const xhr = new XMLHttpRequest();
    xhr.open(
      "POST",
      `${API_BASE_URL}/projects/${projectId}/media?site_id=${selectedSiteId}`,
    );
    xhr.setRequestHeader("Authorization", `Bearer ${token}`);
    xhr.upload.onprogress = (progressEvent) => {
      if (!progressEvent.lengthComputable) return;
      const percent = Math.floor(
        (progressEvent.loaded / progressEvent.total) * 95,
      );
      setUploadProgress(Math.min(percent, 95));
      if (progressEvent.loaded >= progressEvent.total) {
        setUploadStatus("Securing the file in Cloudinary…");
      }
    };
    xhr.onerror = () => {
      setError("Network error while uploading. Check your connection and retry.");
      setUploading(false);
      setUploadStatus("");
    };
    xhr.onabort = () => {
      setError("The upload was interrupted. Please retry.");
      setUploading(false);
      setUploadStatus("");
    };
    xhr.onload = () => {
      let body: ProjectMedia | { detail?: string } | null = null;
      try {
        body = JSON.parse(xhr.responseText);
      } catch {
        setError("The server returned an invalid upload response.");
        setUploading(false);
        setUploadStatus("");
        return;
      }
      if (xhr.status !== 201 || !body || !("id" in body)) {
        setError(
          `${xhr.status}: ${body && "detail" in body && body.detail ? body.detail : "The media upload failed."}`,
        );
        setUploading(false);
        setUploadStatus("");
        return;
      }
      setMedia((current) => [body as ProjectMedia, ...current]);
      setSelectedFile(null);
      if (inputRef.current) inputRef.current.value = "";
      setUploadProgress(100);
      setUploadStatus("Upload complete");
      setNotice("Media uploaded securely and linked to this construction site.");
      setUploading(false);
      window.setTimeout(() => setUploadStatus(""), 2500);
    };
    xhr.send(formData);
  }

  async function loadPreview(item: ProjectMedia) {
    if (!token || previewLoading[item.id] || previewUrls[item.id]) return;
    setPreviewErrors((current) => ({ ...current, [item.id]: "" }));
    setPreviewLoading((current) => ({ ...current, [item.id]: true }));
    try {
      const response = await fetch(
        `${API_BASE_URL}/projects/${projectId}/media/${item.id}/file`,
        {
          headers: { Authorization: `Bearer ${token}` },
          cache: "no-store",
        },
      );
      if (!response.ok) {
        const body = await response.json().catch(() => null);
        throw new Error(responseError(response, body));
      }
      const objectUrl = URL.createObjectURL(await response.blob());
      objectUrls.current.push(objectUrl);
      setPreviewUrls((current) => ({ ...current, [item.id]: objectUrl }));
    } catch (previewError) {
      setPreviewErrors((current) => ({
        ...current,
        [item.id]:
          previewError instanceof Error
            ? previewError.message
            : "Unable to load this private media file.",
      }));
    } finally {
      setPreviewLoading((current) => ({ ...current, [item.id]: false }));
    }
  }

  const hasAccessError =
    error.startsWith("401:") ||
    error.startsWith("403:") ||
    error.startsWith("404:");

  return (
    <main className="progress-page media-page">
      <header className="progress-topbar">
        <Link className="management-brand" href="/">
          <span className="brand-mark"><i /><i /><i /><i /></span>
          <span>buildvision <b>AI</b></span>
        </Link>
        <Link className="management-back" href="/">Back to dashboard</Link>
      </header>

      <div className="progress-content media-content">
        <div className="progress-breadcrumb">
          <Link href="/">Dashboard</Link><span>/</span>
          <span>{project?.name ?? `Project ${projectId}`}</span><span>/</span>
          <strong>Site media</strong>
        </div>
        <div className="progress-heading">
          <div>
            <p className="eyebrow">CONSTRUCTION MEDIA</p>
            <h1>{project?.name ?? "Project site media"}</h1>
            <p>Upload and securely review construction site photos and videos.</p>
          </div>
          <Link className="button-secondary" href={`/projects/${projectId}/progress`}>
            Progress history
          </Link>
        </div>

        {error && (
          <div className="management-alert" role="alert">
            <strong>
              {error.startsWith("401:")
                ? "Your session has expired."
                : error.startsWith("403:")
                  ? "Access denied."
                  : error.startsWith("404:")
                    ? "Project or site unavailable."
                    : "Media request failed."}
            </strong>{" "}
            {error.startsWith("401:")
              ? "Return to the dashboard and sign in again."
              : hasAccessError
                ? "You need project membership, project manager assignment, or administrator access to view project media."
                : error}
            {!token && <Link href="/"> Return to sign in</Link>}
            {token && !hasAccessError && (
              <button onClick={() => void loadData(token)}>Try again</button>
            )}
          </div>
        )}
        {notice && <p className="media-success" role="status">{notice}</p>}

        {loading ? (
          <div className="management-loading">Loading site media…</div>
        ) : !token ? (
          <div className="management-empty">
            <h2>Sign in to view site media</h2>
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
            <section className="media-upload-panel management-panel">
              <div className="management-panel-heading">
                <div>
                  <h2>Add site media</h2>
                  <p>JPEG, PNG, WebP up to 10 MB · MP4, MOV, WebM up to 100 MB</p>
                </div>
              </div>
              {sites.length === 0 ? (
                <div className="management-empty-inline">
                  <strong>Add a construction site first</strong>
                  <span>
                    Media uploads must be associated with a site.{" "}
                    <Link href="/projects">Open project management</Link>
                  </span>
                </div>
              ) : (
                <form className="media-upload-form" onSubmit={submitUpload}>
                  <label htmlFor="media-site">Construction site</label>
                  <select
                    id="media-site"
                    required
                    value={selectedSiteId}
                    onChange={(event) => setSelectedSiteId(event.target.value)}
                    disabled={uploading}
                  >
                    {sites.map((site) => (
                      <option key={site.id} value={site.id}>{site.name}</option>
                    ))}
                  </select>
                  <label htmlFor="media-file">Photo or video</label>
                  <input
                    ref={inputRef}
                    id="media-file"
                    type="file"
                    accept={ACCEPTED_TYPES}
                    required
                    disabled={uploading}
                    onChange={(event) => chooseFile(event.target.files?.[0] ?? null)}
                  />
                  {selectedFile && (
                    <p className="media-selected-file">
                      {selectedFile.name} · {formatBytes(selectedFile.size)}
                    </p>
                  )}
                  {uploading && (
                    <div className="media-upload-progress" aria-live="polite">
                      <div className="media-progress-track">
                        <span style={{ width: `${uploadProgress}%` }} />
                      </div>
                      <div>
                        <span>{uploadStatus}</span>
                        <span>{uploadProgress}%</span>
                      </div>
                    </div>
                  )}
                  <button
                    className="button-primary"
                    type="submit"
                    disabled={uploading || !selectedFile || !selectedSiteId}
                  >
                    {uploading ? "Uploading…" : "Upload media"}
                  </button>
                </form>
              )}
            </section>

            <section className="media-gallery-section">
              <div className="management-panel-heading">
                <div>
                  <h2>Project media</h2>
                  <p>{media.length} file{media.length === 1 ? "" : "s"} · private to authorized project users</p>
                </div>
                <button
                  className="button-secondary"
                  onClick={() => token && void loadData(token)}
                  disabled={loading}
                >
                  Refresh
                </button>
              </div>
              {media.length === 0 ? (
                <div className="management-empty-inline media-empty">
                  <strong>No media uploaded yet</strong>
                  <span>Uploaded construction photos and videos will appear here.</span>
                </div>
              ) : (
                <div className="media-gallery">
                  {media.map((item) => (
                    <article className="media-card" key={item.id}>
                      <div className="media-preview">
                        {previewUrls[item.id] ? (
                          item.resource_type === "image" ? (
                            // eslint-disable-next-line @next/next/no-img-element
                            <img src={previewUrls[item.id]} alt={item.original_filename} />
                          ) : (
                            <video src={previewUrls[item.id]} controls preload="metadata">
                              Your browser does not support video playback.
                            </video>
                          )
                        ) : (
                          <div className="media-preview-placeholder">
                            <span>{item.resource_type === "image" ? "PHOTO" : "VIDEO"}</span>
                            <strong>{item.resource_type === "image" ? "▧" : "▶"}</strong>
                            <button
                              className="button-secondary"
                              onClick={() => void loadPreview(item)}
                              disabled={previewLoading[item.id]}
                            >
                              {previewLoading[item.id] ? "Loading private file…" : "Load preview"}
                            </button>
                          </div>
                        )}
                      </div>
                      <div className="media-card-details">
                        <strong title={item.original_filename}>{item.original_filename}</strong>
                        <span>{item.site.name} · {formatBytes(item.file_size)}</span>
                        <span>Uploaded by {item.uploader.full_name}</span>
                        <time dateTime={item.uploaded_at}>{formatTimestamp(item.uploaded_at)}</time>
                        {previewErrors[item.id] && (
                          <p className="form-error" role="alert">
                            {previewErrors[item.id]}{" "}
                            <button onClick={() => void loadPreview(item)}>Retry</button>
                          </p>
                        )}
                      </div>
                    </article>
                  ))}
                </div>
              )}
            </section>
          </>
        )}
      </div>
    </main>
  );
}
