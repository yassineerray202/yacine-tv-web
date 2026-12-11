import type { Category, Channel, ProviderAdapter, StreamSource } from "../types";
const base = import.meta.env.VITE_PROVIDER_API_BASE_URL?.replace(/\/$/, "");
const token = import.meta.env.VITE_PROVIDER_API_TOKEN;
type Catalog = { format?: string; categories: Category[]; channels: Channel[] };
let catalogPromise: Promise<Catalog> | undefined;
async function staticCatalog(): Promise<Catalog> {
  if (!catalogPromise) catalogPromise = fetch("/channels.json", { cache: "no-store" }).then(async r => {
    if (!r.ok) throw new Error("Channel catalogue is not published yet. Import your yacine_channels.json file first.");
    return r.json() as Promise<Catalog>;
  }).catch(e => { catalogPromise = undefined; throw e; });
  return catalogPromise;
}
async function request<T>(path: string): Promise<T> {
  if (!base) throw new Error("Provider API is not configured.");
  const response = await fetch(`${base}/${path.replace(/^\//, "")}`, { headers: { Accept: "application/json", ...(token ? { Authorization: `Bearer ${token}` } : {}) } });
  if (!response.ok) throw new Error(`Provider request failed (${response.status}).`);
  return response.json() as Promise<T>;
}
export const provider: ProviderAdapter = {
  async getCategories() {
    if (!base) return (await staticCatalog()).categories ?? [];
    const payload = await request<{ data?: Category[] } | Category[]>("categories");
    return Array.isArray(payload) ? payload : payload.data ?? [];
  },
  async getChannels(categoryId) {
    if (!base) return ((await staticCatalog()).channels ?? []).filter(c => c.categoryId === categoryId);
    const payload = await request<{ data?: Channel[] } | Channel[]>(`categories/${encodeURIComponent(categoryId)}/channels`);
    return (Array.isArray(payload) ? payload : payload.data ?? []).map(c => ({ ...c, categoryId: c.categoryId || categoryId }));
  },
  async getStream(channelId) {
    if (!base) return (await staticCatalog()).channels.find(c => c.id === channelId)?.streams ?? [];
    const payload = await request<{ data?: StreamSource[] } | StreamSource[]>(`channels/${encodeURIComponent(channelId)}/stream`);
    return Array.isArray(payload) ? payload : payload.data ?? [];
  }
};