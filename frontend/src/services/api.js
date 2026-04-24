import axios from "axios";

const baseURL = import.meta.env.VITE_API_BASE || "/api";

const api = axios.create({
  baseURL,
  headers: { "Content-Type": "application/json" },
});

api.interceptors.request.use((config) => {
  const jwt =
    typeof localStorage !== "undefined" ? localStorage.getItem("jt_jwt") : null;
  if (jwt) {
    config.headers = config.headers || {};
    config.headers.Authorization = `Bearer ${jwt}`;
  }
  return config;
});

api.interceptors.response.use(
  (resp) => resp,
  (err) => Promise.reject(err),
);

export async function get(path, config) {
  const { data } = await api.get(path, config);
  return data;
}

export async function post(path, body, config) {
  const { data } = await api.post(path, body, config);
  return data;
}

export async function del(path, config) {
  const { data } = await api.delete(path, config);
  return data;
}

export function stream(path, { onDelta, onDone, onError, body, signal } = {}) {
  const url = baseURL.replace(/\/+$/, "") + path;
  const controller = new AbortController();
  if (signal) signal.addEventListener("abort", () => controller.abort());

  fetch(url, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Accept: "text/event-stream",
      ...(localStorage.getItem("jt_jwt")
        ? { Authorization: `Bearer ${localStorage.getItem("jt_jwt")}` }
        : {}),
    },
    body: body ? JSON.stringify(body) : undefined,
    signal: controller.signal,
  })
    .then(async (resp) => {
      if (!resp.ok || !resp.body) throw new Error(`HTTP ${resp.status}`);
      const reader = resp.body.getReader();
      const decoder = new TextDecoder();
      let buffer = "";
      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });
        const chunks = buffer.split("\n\n");
        buffer = chunks.pop() || "";
        for (const raw of chunks) {
          const line = raw
            .split("\n")
            .find((l) => l.startsWith("data:"));
          if (!line) continue;
          try {
            const evt = JSON.parse(line.slice(5).trim());
            if (evt.done) onDone && onDone();
            else if (evt.delta) onDelta && onDelta(evt.delta);
          } catch {
            /* ignore malformed frame */
          }
        }
      }
      onDone && onDone();
    })
    .catch((err) => onError && onError(err));

  return () => controller.abort();
}

export default api;
