
const BASE = (
  import.meta.env.VITE_API_BASE_URL || "/api"
).replace(/\/+$/, "");

export const getToken = () => sessionStorage.getItem("ctms_access_token");

export const setToken = (token) =>
  sessionStorage.setItem("ctms_access_token", token);

export const clearToken = () =>
  sessionStorage.removeItem("ctms_access_token");

export async function api(path, options = {}) {
  const normalizedPath = path.startsWith("/") ? path : `/${path}`;
  const headers = new Headers(options.headers || {});

  if (getToken()) {
    headers.set("Authorization", `Bearer ${getToken()}`);
  }

  if (
    options.body &&
    !(options.body instanceof FormData) &&
    !headers.has("Content-Type")
  ) {
    headers.set("Content-Type", "application/json");
  }

  let response;

  try {
    response = await fetch(`${BASE}${normalizedPath}`, {
      ...options,
      headers,
    });
  } catch {
    throw new Error(
      "Cannot connect to the backend. Check that FastAPI is running on port 8000."
    );
  }

  const contentType = response.headers.get("content-type") || "";
  const body = contentType.includes("application/json")
    ? await response.json()
    : await response.text();

  if (!response.ok) {
    let message = `Request failed (${response.status})`;

    if (typeof body === "string" && body.trim()) {
      message = body;
    } else if (body && typeof body.detail === "string") {
      message = body.detail;
    } else if (body && Array.isArray(body.detail)) {
      message = body.detail
        .map((error) => error.msg || JSON.stringify(error))
        .join("; ");
    } else if (body && typeof body.detail === "object" && body.detail !== null) {
      message = JSON.stringify(body.detail);
    }

    throw new Error(message);
  }

  return body;
}

export async function downloadDocument(document) {
  const response = await fetch(`${BASE}/staff/documents/${document.id}`, {
    headers: {Authorization: `Bearer ${getToken()}`},
  });
  if (!response.ok) throw new Error("Unable to download document (" + response.status + ")");
  const url = URL.createObjectURL(await response.blob());
  const link = documentElement('a');
  link.href = url;
  link.download = document.name || 'supporting-document';
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
function documentElement(tag) { return window.document.createElement(tag); }
