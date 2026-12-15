import axios from "axios";

// Calls go to "/api/*", which Vite proxies to the FastAPI backend (:8000).
const api = axios.create({ baseURL: "/api" });

// --- session (JWT) ---
export function getToken() {
  return localStorage.getItem("token");
}
export function getUser() {
  try {
    return JSON.parse(localStorage.getItem("user"));
  } catch {
    return null;
  }
}
export function setSession(token, user) {
  localStorage.setItem("token", token);
  localStorage.setItem("user", JSON.stringify(user));
}
export function logout() {
  localStorage.removeItem("token");
  localStorage.removeItem("user");
}

// Attach the JWT to every request.
api.interceptors.request.use((cfg) => {
  const t = getToken();
  if (t) cfg.headers.Authorization = `Bearer ${t}`;
  return cfg;
});

// If the token is missing/expired, kick back to login.
api.interceptors.response.use(
  (res) => res,
  (err) => {
    if (err?.response?.status === 401 && !location.pathname.startsWith("/login")) {
      logout();
      location.href = "/login";
    }
    return Promise.reject(err);
  }
);

export default api;

export const auth = {
  login: (email, password) => api.post("/auth/login", { email, password }),
  register: (email, password, role) =>
    api.post("/auth/register", { email, password, role }),
  reset: (email, new_password) => api.post("/auth/reset", { email, new_password }),
};
