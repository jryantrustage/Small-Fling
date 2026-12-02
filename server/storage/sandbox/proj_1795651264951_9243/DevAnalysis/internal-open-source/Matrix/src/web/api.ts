export async function request<T>(url: string, init?: RequestInit): Promise<T> {
  const attempts = !init?.method || init.method === 'GET' ? 3 : 1;
  for (let attempt = 0; attempt < attempts; attempt += 1) {
    try {
      const response = await fetch(url, init);
      const text = await response.text();
      let body;
      try { body = JSON.parse(text); }
      catch { throw new Error('The local server is starting or unavailable. Please try again shortly.'); }
      if (!response.ok) {
        if (response.status < 500) throw Object.assign(new Error(body.error ?? `Request failed (${response.status}).`), { retryable: false });
        throw new Error(body.error ?? 'The local server is temporarily unavailable.');
      }
      return body as T;
    } catch (error) {
      if (attempt === attempts - 1 || (error as { retryable?: boolean }).retryable === false) {
        throw error instanceof TypeError ? new Error('Unable to connect to the local server. Please try again shortly.') : error;
      }
      await new Promise(resolve => setTimeout(resolve, 500 * (attempt + 1)));
    }
  }
  throw new Error('Unable to reach the local server.');
}
