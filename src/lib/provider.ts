import type { Category, Channel, ProviderAdapter, StreamSource } from "../types";

// Confirmed from the decompiled Yacine TV Retrofit configuration.
export const providerBaseUrl = "https://deft.yacinelive.com/api";

type ApiEnvelope<T> = { data?: T[] } | T[];

async function request<T>(path: string): Promise<T[]> {
  const controller = new AbortController();
  const timer = window.setTimeout(() => controller.abort(), 20000);
  const cleanPath = path.startsWith("/") ? path.slice(1) : path;
  let response: Response;

  try {
    response = await fetch(`${providerBaseUrl}/${cleanPath}`, {
      headers: { Accept: "application/json" },
      cache: "no-store",
      signal: controller.signal,
    });
  } catch (error) {
    if (error instanceof DOMException && error.name === "AbortError") {
      throw new Error("The Yacine catalogue request timed out. Please retry.");
    }
    throw new Error("Could not reach the Yacine catalogue API. The API may be offline or may block browser cross-origin requests (CORS).");
  } finally {
    window.clearTimeout(timer);
  }

  if (!response.ok) {
    throw new Error(`Yacine catalogue API returned HTTP ${response.status} for ${path}.`);
  }

  const payload = await response.json() as ApiEnvelope<T>;
  return Array.isArray(payload) ? payload : Array.isArray(payload.data) ? payload.data : [];
}

type ApiCategory = { id: string | number; name?: string; title?: string; logo?: string; icon?: string };
type ApiChannel = { id: string | number; name?: string; logo?: string | null };

function normalizeCategory(item: ApiCategory, parentId?: string): Category {
  return {
    id: String(item.id),
    name: String(item.name || item.title || "Category"),
    icon: item.icon || item.logo || null,
    parentId: parentId || null,
  };
}

function normalizeChannel(item: ApiChannel, categoryId: string): Channel {
  return {
    id: String(item.id),
    name: String(item.name || "Unknown channel"),
    categoryId,
    logo: item.logo || null,
    streams: [],
  };
}

export const provider: ProviderAdapter = {
  async getCategories(parentId) {
    const path = parentId ? `categories/${encodeURIComponent(parentId)}` : "categories";
    const rows = await request<ApiCategory>(path);
    return rows.filter(item => item && item.id !== undefined && item.id !== null)
      .map(item => normalizeCategory(item, parentId));
  },

  async getChannels(categoryId) {
    const rows = await request<ApiChannel>(`categories/${encodeURIComponent(categoryId)}/channels`);
    return rows.filter(item => item && item.id !== undefined && item.id !== null)
      .map(item => normalizeChannel(item, categoryId));
  },

  async searchChannels(query) {
    const rows = await request<ApiChannel>(`search?query=${encodeURIComponent(query)}`);
    return rows.filter(item => item && item.id !== undefined && item.id !== null)
      .map(item => normalizeChannel(item, "search"));
  },

  // The inspected Channel model contains only id, name and logo.
  // No stream URL or confirmed playback endpoint was found in the source.
  async getStream(_channelId): Promise<StreamSource[]> {
    throw new Error("This channel catalogue provides metadata only. No authorized playback URL is available from the inspected API.");
  },
};
