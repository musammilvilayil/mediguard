import axios from "axios";

// Same origin in every set-up: nginx proxies /api in Docker, Vite proxies it in development.
export const api = axios.create({ baseURL: "/api", timeout: 30_000 });

export async function getHealth(signal) {
  const { data } = await api.get("/health", { signal });
  return data;
}
