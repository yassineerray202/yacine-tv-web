import type { Category, Channel, ProviderAdapter, StreamSource } from "../types";

const configuredBase = import.meta.env.VITE_PROVIDER_API_BASE_URL?.trim();
export const providerBaseUrl = configuredBase
  ? (/^https?:\\/\\//i.test(configuredBase) ? configuredBase : "https://" + configuredBase).replace(/\\/+$/, "")
  : "";

type ApiPayload<T> = { data?: T[] } | T[];

async function request<T>(path: string): Promise<T[]> {
  if (!providerBaseUrl) {
    throw new Error("The Yacine API service is not deployed yet. Deploy this repository with Render using render.yaml.");
  }
  let response: Response;
  try {
    response = await fetch(providerBaseUrl + "/" + path.replace(/^\\/+/, ""), {
      headers: { Accept: "application/json" },
      cache: "no-store",
    });
  } catch {
    throw new Error("Cannot reach the Yacine API service. Check the backend deployment and its health page.");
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
