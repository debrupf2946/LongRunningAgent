import axios from "axios";

const BACKEND_URL = process.env.REACT_APP_BACKEND_URL || "";
export const API_BASE = `${BACKEND_URL}/api`;

export const api = axios.create({
  baseURL: API_BASE,
  headers: { "Content-Type": "application/json" },
  timeout: 60000,
});

export const ClientsAPI = {
  list: () => api.get("/clients").then((r) => r.data.clients),
  get: (name) => api.get(`/clients/${name}`).then((r) => r.data),
  create: (payload) => api.post("/clients", payload).then((r) => r.data),
  timeline: (name) => api.get(`/clients/${name}/timeline`).then((r) => r.data.events),
  topics: (name) => api.get(`/clients/${name}/topics`).then((r) => r.data.topics),
  meetings: (name) => api.get(`/clients/${name}/meetings`).then((r) => r.data.meetings),
  meeting: (name, id) => api.get(`/clients/${name}/meetings/${id}`).then((r) => r.data),
  startMeeting: (name, body) =>
    api.post(`/clients/${name}/meetings/start`, body).then((r) => r.data),
  meetingStatus: (name, id) =>
    api.get(`/clients/${name}/meetings/${id}/status`).then((r) => r.data),
  docs: (name) => api.get(`/clients/${name}/docs`).then((r) => r.data.docs),
  uploadDoc: (name, file) => {
    const form = new FormData();
    form.append("file", file);
    return axios
      .post(`${API_BASE}/clients/${name}/docs`, form, {
        headers: { "Content-Type": "multipart/form-data" },
      })
      .then((r) => r.data);
  },
  chat: (name, message, session_id) =>
    api
      .post(`/clients/${name}/chat`, { message, session_id })
      .then((r) => r.data),
  threads: (name) => api.get(`/clients/${name}/threads`).then((r) => r.data.threads),
  thread: (name, id) => api.get(`/clients/${name}/threads/${id}`).then((r) => r.data),
  createThread: (name, title) =>
    api.post(`/clients/${name}/threads`, { title }).then((r) => r.data),
  deleteThread: (name, id) => api.delete(`/clients/${name}/threads/${id}`).then((r) => r.data),
  sows: (name) => api.get(`/clients/${name}/sow`).then((r) => r.data.sows),
  generateSow: (name) => api.post(`/clients/${name}/sow/generate`).then((r) => r.data),
  sowDownloadUrl: (name, filename) =>
    `${API_BASE}/clients/${name}/sow/${filename}`,
};
