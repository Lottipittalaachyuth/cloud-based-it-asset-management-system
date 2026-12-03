export async function request(path, { token, method = 'GET', data, signal } = {}) {
  const headers = {};
  if (data !== undefined) headers['Content-Type'] = 'application/json';
  if (token) headers.Authorization = `Bearer ${token}`;
  const response = await fetch(`/api/v1${path}`, {
    method, headers, signal, body: data === undefined ? undefined : JSON.stringify(data),
  });
  if (response.status === 204) return;
  const payload = await response.json().catch(() => ({}));
  if (!response.ok) {
    const error = new Error(payload.error?.message ||
      (typeof payload.detail === 'string' ? payload.detail : 'The request could not be completed.'));
    error.status = response.status;
    throw error;
  }
  return payload;
}
