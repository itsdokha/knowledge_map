export class ApiError extends Error {
  constructor(status, body) {
    super(body?.message || "Сервер недоступен, попробуйте ещё раз");
    this.status = status;
    this.code = body?.code;
  }
}

export async function api(path, { method = "GET", body, headers } = {}) {
  const res = await fetch(`/api/v1${path}`, {
    method,
    headers: { ...(body ? { "Content-Type": "application/json" } : {}), ...headers },
    body: body ? JSON.stringify(body) : undefined,
    credentials: "same-origin",
    cache: "no-store",
  });
  if (res.status === 204) return null;
  const data = await res.json().catch(() => null);
  if (!res.ok) throw new ApiError(res.status, data);
  return data;
}
