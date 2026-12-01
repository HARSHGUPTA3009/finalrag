export const API_URL = (import.meta.env.VITE_API_URL || "http://localhost:8000").replace(/\/$/, "");

const KEY = "finalrag-passcode";
export function getPasscode() {
  try { return sessionStorage.getItem(KEY) || ""; } catch { return ""; }
}
export function setPasscode(v) {
  try { v ? sessionStorage.setItem(KEY, v) : sessionStorage.removeItem(KEY); } catch { }
}

async function request(path, { method = "GET", body, passcode = getPasscode(), form } = {}) {
  const headers = { "X-Demo-Passcode": passcode };
  if (body) headers["Content-Type"] = "application/json";
  let res;
  try {
    res = await fetch(`${API_URL}${path}`, { method, headers, body: form || (body && JSON.stringify(body)) });
  } catch {
    throw new Error(`Can't reach the server at ${API_URL}. If it's on Render's free plan it may be waking up: wait 30-60 seconds and try again.`);
  }
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    const err = new Error(data.detail ? (typeof data.detail === "string" ? data.detail : JSON.stringify(data.detail)) : `Request failed (${res.status})`);
    err.status = res.status;
    throw err;
  }
  return data;
}

export const checkPasscode = (passcode) => request("/sources", { passcode });
export const ask = (question, sessionId, mode) =>
  request("/chat", { method: "POST", body: { question, session_id: sessionId, mode } });
export const listSources = () => request("/sources");
export const fileUrl = (name, page) =>
  `${API_URL}/files/${encodeURIComponent(name)}?passcode=${encodeURIComponent(getPasscode())}${page ? `#page=${page}` : ""}`;

export function upload(file, docType, onProgress) {
  return new Promise((resolve, reject) => {
    const form = new FormData();
    form.append("file", file);
    form.append("doc_type", docType);
    const xhr = new XMLHttpRequest();
    xhr.open("POST", `${API_URL}/upload`);
    xhr.setRequestHeader("X-Demo-Passcode", getPasscode());
    xhr.upload.onprogress = (e) => e.lengthComputable && onProgress(Math.round((e.loaded / e.total) * 100));
    xhr.onload = () => {
      let data = {};
      try { data = JSON.parse(xhr.responseText); } catch { }
      xhr.status < 300 ? resolve(data) : reject(new Error(data.detail || `Upload failed (${xhr.status})`));
    };
    xhr.onerror = () => reject(new Error("Upload failed: server not reachable"));
    xhr.send(form);
  });
}
