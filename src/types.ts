export type Category = { id: string; name: string; icon?: string | null };
export type StreamSource = { name?: string; url: string; type?: "hls" | "dash"; headers?: Record<string, string> };
export type Channel = {
  id: string; name: string; categoryId: string; logo?: string | null;
  status?: "online" | "offline" | "unknown"; description?: string | null;
  streams?: StreamSource[];
};
export type ProviderAdapter = {
  getCategories(): Promise<Category[]>;
  getChannels(categoryId: string): Promise<Channel[]>;
  getStream(channelId: string): Promise<StreamSource[]>;
};
export type NavKey = "home" | "live" | "categories" | "favorites" | "recent" | "settings" | "admin";