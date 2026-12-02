export class ApiError extends Error {
  constructor(message, status) {
    super(message);
    this.status = status;
  }
}

export async function api(path, { method = "GET", data, form } = {}) {
  const headers = {};
  if (method !== "GET") headers["X-Repository-Request"] = "1";
  if (data) headers["Content-Type"] = "application/json";
  const response = await fetch(`/api${path}`, {
    method, headers, body: form ?? (data ? JSON.stringify(data) : undefined),
    credentials: "same-origin",
  });
  const result = await response.json().catch(() => ({}));
  if (!response.ok) throw new ApiError(result.error || "No se pudo completar la solicitud.", response.status);
  return result;
}
