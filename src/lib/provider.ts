import type { Category, Channel, ProviderAdapter, StreamSource } from "../types";

const base = import.meta.env.VITE_PROVIDER_API_BASE_URL?.replace(/\/$/, "");
const token = import.meta.env.VITE_PROVIDER_API_TOKEN;

async function request<T>(path: string): Promise<T> {
  if (!base) throw new Error("Provider API is not configured. Add VITE_PROVIDER_API_BASE_URL in your deployment environment.");
  const response = await fetch(`${base}/${path.replace(/^\//, "")}`, {
    headers: { Accept: "application/json", ...(token ? { Authorization: `Bearer ${token}` } : {}) }
  });
  if (!response.ok) throw new Error(`Provider request failed (${response.status}).`);
  return response.json() as Promise<T>;
}

// Expected normalized endpoints: GET /categories, GET /categories/:id/channels,
// GET /channels/:id/stream. Implement these on a server you control; never expose
// private provider credentials in browser code.
export const provider: ProviderAdapter = {
  async getCategories() {
    const payload = await request<{ data?: Category[] } | Category[]>("categories");
    return Array.isArray(payload) ? payload : payload.data ?? [];
  },
  async getChannels(categoryId) {
    const payload = await request<{ data?: Channel[] } | Channel[]>(`categories/${encodeURIComponent(categoryId)}/channels`);
    return (Array.isArray(payload) ? payload : payload.data ?? []).map(c => ({ ...c, categoryId: c.categoryId || categoryId }));
  },
  async getStream(channelId) {
    const payload = await request<{ data?: StreamSource[] } | StreamSource[]>(`channels/${encodeURIComponent(channelId)}/stream`);
    return Array.isArray(payload) ? payload : payload.data ?? [];
  }
};