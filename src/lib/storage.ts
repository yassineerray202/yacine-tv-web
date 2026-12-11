const key = "yacine-tv-web";
type LocalState = { favorites: string[]; recent: string[] };
const empty: LocalState = { favorites: [], recent: [] };
export function readState(): LocalState {
  try { return { ...empty, ...JSON.parse(localStorage.getItem(key) || "{}") }; } catch { return empty; }
}
export function writeState(state: LocalState) { localStorage.setItem(key, JSON.stringify(state)); }
export function toggleFavorite(id: string, state: LocalState): LocalState {
  return { ...state, favorites: state.favorites.includes(id) ? state.favorites.filter(x => x !== id) : [...state.favorites, id] };
}
export function recordRecent(id: string, state: LocalState): LocalState {
  return { ...state, recent: [id, ...state.recent.filter(x => x !== id)].slice(0, 30) };
}