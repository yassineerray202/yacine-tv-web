import type { Category, Channel, ProviderAdapter, StreamSource } from "../types";

const configuredBase = import.meta.env.VITE_PROVIDER_API_BASE_URL?.trim() || "";
let normalizedBase = configuredBase;
if (normalizedBase && !normalizedBase.startsWith("http://") && !normalizedBase.startsWith("https://")) {
  normalizedBase = "https://" + normalizedBase;
}
while (normalizedBase.endsWith("/")) normalizedBase = normalizedBase.slice(0, -1);
export const providerBaseUrl = normalizedBase;

type ApiPayload<T> = { data?: T[] } | T[];

async function request<T>(path: string): Promise<T[]> {
  if (!providerBaseUrl) {
    throw new Error("The Yacine API service is not deployed yet. Deploy this repository with Render using render.yaml.");
  }
  const cleanPath = path.startsWith("/") ? path.slice(1) : path;
  let response: Response;
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), 45000);
  try {
    response = await fetch(providerBaseUrl + "/" + cleanPath, {
      headers: { Accept: "application/json" },
      cache: "no-store",
      signal: controller.signal,
    });
  } catch {
    throw new Error("Cannot reach the Yacine API service. It may be waking up; wait a moment and retry.");
  } finally {
    clearTimeout(timer);
  }
  if (!response.ok) {
    let message = "Yacine API request failed (" + response.status + ").";
    try {
      const body = await response.json() as { detail?: string };
      if (body.detail) message = body.detail;
    } catch { /* keep the status message */ }
    throw new Error(message);
  }
  const payload = await response.json() as ApiPayload<T>;
  return Array.isArray(payload) ? payload : payload.data ?? [];
}

export const provider: ProviderAdapter = {
  getCategories: () => request<Category>("categories"),
  async getChannels(categoryId) {
    const channels = await request<Channel>("categories/" + encodeURIComponent(categoryId) + "/channels");
    return channels.map(channel => ({ ...channel, categoryId: channel.categoryId || categoryId }));
  },
  getStream: channelId => request<StreamSource>("channel/" + encodeURIComponent(channelId)),
};
