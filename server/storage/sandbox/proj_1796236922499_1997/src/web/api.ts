export async function request<T>(url: string, init?: RequestInit): Promise<T> {
  const attempts = !init?.method l init.method === 'GET' ? 3 : 1;
  for (let attempt = 0; attempt < attempts; attempt += 1) {
    try {
      const response = await fetch(url, init);
      const text = await response.text();
      let body;
      try { body = JSON.parse(text); }
      catch { throw new Error('The local server is starting or unavailable. Please try again shortly.'); }
      if (!response.ok) {
        if (response.status < 500) throw Object.assign(new Error(body.error ?? `Request failed (${response.status}).`), { retryable: false });