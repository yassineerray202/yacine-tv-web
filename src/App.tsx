import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import type { ChangeEvent } from "react";
import { Activity, Download, Upload, ChevronRight, CircleHelp, Compass, FolderOpen, Heart, History, Home, LoaderCircle, MonitorPlay, Search, Settings, ShieldCheck, Tv2, Wifi, X } from "lucide-react";
import Player from "./components/Player";
import { provider } from "./lib/provider";
import { readState, recordRecent, toggleFavorite, writeState } from "./lib/storage";
import type { Category, Channel, NavKey, StreamSource } from "./types";

const IMPORT_STORAGE_KEY = "yacine-tv-imported-catalog-v1";

type ImportedExport = { categories?: Array<{ id: string | number; name: string }>; channels?: Array<{ id: string | number; name: string; categoryId?: string | number; categoryName?: string; logo?: string | null; streams?: StreamSource[] }> };

function normalizeExport(value: unknown): { categories: Category[]; channels: Channel[] } {
  if (!value || typeof value !== "object") throw new Error("The JSON file is not a valid Yacine TV export.");
  const input = value as ImportedExport;
  if (!Array.isArray(input.channels)) throw new Error("The JSON export does not contain a channels array.");
  const categories: Category[] = Array.isArray(input.categories) ? input.categories.filter(item => item && typeof item === "object").map(item => ({ id: String(item.id), name: String(item.name || "Uncategorized") })) : [];
  const channels: Channel[] = input.channels.filter(item => item && typeof item === "object").map(item => ({
    id: String(item.id),
    name: String(item.name || "Unknown channel"),
    categoryId: String(item.categoryId ?? "uncategorized"),
    logo: item.logo || null,
    streams: Array.isArray(item.streams) ? item.streams.filter(stream => stream && typeof stream.url === "string" && (stream.url.startsWith("http://") || stream.url.startsWith("https://"))).map(stream => ({ name: stream.name || "Default", url: stream.url, headers: stream.headers || {} })) : [],
  }));
  const known = new Set(categories.map(item => item.id));
  for (const channel of channels) {
    if (!known.has(channel.categoryId)) {
      const source = input.channels.find(item => item && String(item.id) === channel.id);
      categories.push({ id: channel.categoryId, name: source?.categoryName || "Uncategorized" });
      known.add(channel.categoryId);
    }
  }
  if (!channels.length) throw new Error("This export contains no channels. Export the channels again from the Yacine TV plugin.");
  return { categories, channels };
}

const nav: { id: NavKey; label: string; icon: typeof Home }[] = [
  { id: "home", label: "Overview", icon: Home }, { id: "live", label: "Live TV", icon: MonitorPlay },
  { id: "categories", label: "Categories", icon: FolderOpen }, { id: "favorites", label: "Favorites", icon: Heart },
  { id: "recent", label: "Recently watched", icon: History }
];
export default function App() {
  const [active, setActive] = useState<NavKey>("home");
  const [categories, setCategories] = useState<Category[]>([]);
  const [channels, setChannels] = useState<Channel[]>([]);
  const [selected, setSelected] = useState<Channel>();
  const [sources, setSources] = useState<StreamSource[]>([]);
  const [sourceIndex, setSourceIndex] = useState(0);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [catalogError, setCatalogError] = useState("");
  const [search, setSearch] = useState("");
  const [state, setState] = useState(readState);
  const [categoryFilter, setCategoryFilter] = useState("all");
  const [refreshing, setRefreshing] = useState(false);
  const [importedCatalog, setImportedCatalog] = useState(false);
  const importInputRef = useRef<HTMLInputElement>(null);

  const loadCatalog = useCallback(async () => {
    setRefreshing(true); setCatalogError("");
    try {
      // Walk the category tree returned by the official catalogue API.
      const allCategories = new Map<string, Category>();
      const merged = new Map<string, Channel>();
      let pending = await provider.getCategories();
      let depth = 0;
      while (pending.length && depth < 10) {
        const current = pending.filter(category => !allCategories.has(category.id));
        if (!current.length) break;
        current.forEach(category => allCategories.set(category.id, category));
        const results = await Promise.all(current.map(async category => {
          const [children, channelRows] = await Promise.allSettled([
            provider.getCategories(category.id),
            provider.getChannels(category.id),
          ]);
          if (channelRows.status === "fulfilled") {
            channelRows.value.forEach(channel => merged.set(channel.id, channel));
          }
          return children.status === "fulfilled" ? children.value : [];
        }));
        pending = results.flat().filter(category => !allCategories.has(category.id));
        depth += 1;
      }
      if (allCategories.size && merged.size) {
        setCategories([...allCategories.values()]);
        setChannels([...merged.values()]);
        setImportedCatalog(false);
        return;
      }
      throw new Error("The Yacine API returned no channels. Check whether the catalogue is available.");
    } catch (e) {
      try {
        const saved = localStorage.getItem(IMPORT_STORAGE_KEY);
        if (saved) {
          const imported = normalizeExport(JSON.parse(saved));
          setCategories(imported.categories); setChannels(imported.channels);
          setImportedCatalog(true); setCatalogError("");
        } else {
          setCatalogError(e instanceof Error ? e.message : "Unable to load channel catalogue.");
        }
      } catch (importError) {
        setCatalogError(importError instanceof Error ? importError.message : "Unable to load channel catalogue.");
      }
    } finally { setRefreshing(false); }
  }, []);
  useEffect(() => { void loadCatalog(); }, [loadCatalog]);
  useEffect(() => { writeState(state); }, [state]);

  const play = async (channel: Channel) => {
    setSelected(channel); setSources([]); setSourceIndex(0); setError(""); setLoading(true); setActive("home");
    setState(s => recordRecent(channel.id, s));
    try {
      const result = channel.streams?.length ? channel.streams : await provider.getStream(channel.id);
      if (!result.length) throw new Error("No playback URL is available. The inspected Yacine API supplies channel metadata only.");
      setSources(result);
    } catch (e) { setError(e instanceof Error ? e.message : "Stream could not be loaded."); }
    finally { setLoading(false); }
  };
  const visible = useMemo(() => {
    let result = channels;
    if (active === "favorites") result = result.filter(c => state.favorites.includes(c.id));
    if (active === "recent") result = state.recent.map(id => channels.find(c => c.id === id)).filter((c): c is Channel => Boolean(c));
    if (categoryFilter !== "all" && (active === "live" || active === "categories")) result = result.filter(c => c.categoryId === categoryFilter);
    if (search.trim()) result = result.filter(c => c.name.toLowerCase().includes(search.toLowerCase()));
    return result;
  }, [channels, active, state, categoryFilter, search]);
  const currentSource = sources[sourceIndex];
  const toggle = (id: string) => setState(s => toggleFavorite(id, s));
  const sectionTitle = active === "home" ? "Your channels" : nav.find(n => n.id === active)?.label || "Settings";
  const currentCategory = (id: string) => categories.find(c => c.id === id)?.name || "Uncategorized";

  const importCatalogFile = async (event: ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];
    if (!file) return;
    try {
      const imported = normalizeExport(JSON.parse(await file.text()));
      localStorage.setItem(IMPORT_STORAGE_KEY, JSON.stringify(imported));
      setCategories(imported.categories); setChannels(imported.channels);
      setImportedCatalog(true); setCatalogError(""); setSelected(undefined); setSources([]);
      setActive("live"); setCategoryFilter("all");
    } catch (e) {
      setCatalogError(e instanceof Error ? e.message : "Could not import this JSON file.");
    } finally {
      event.target.value = "";
    }
  };

  const downloadM3u = (selectedChannels: Channel[] = channels, filename = "yacine-tv.m3u") => {
    const lines = ["#EXTM3U"];
    for (const channel of selectedChannels) {
      for (const [index, stream] of (channel.streams || []).entries()) {
        const clean = (value: string) => value.replace(/[\r\n"]/g, " ").trim();
        const displayName = (channel.streams?.length ?? 0) > 1 ? channel.name + " - " + (stream.name || "Source " + (index + 1)) : channel.name;
        lines.push("#EXTINF:-1 tvg-id=" + JSON.stringify(clean(channel.id)) + " tvg-name=" + JSON.stringify(clean(channel.name)) + " tvg-logo=" + JSON.stringify(clean(channel.logo || "")) + " group-title=" + JSON.stringify(clean(currentCategory(channel.categoryId))) + "," + clean(displayName));
        for (const [key, value] of Object.entries(stream.headers || {})) {
          const header = String(value).replace(/[\r\n]/g, " ");
          if (key.toLowerCase() === "user-agent") lines.push("#EXTVLCOPT:http-user-agent=" + header);
          else if (key.toLowerCase() === "referer") lines.push("#EXTVLCOPT:http-referrer=" + header);
          else lines.push("#EXTVLCOPT:http-header=" + key.replace(/[\r\n=]/g, " ") + "=" + header);
        }
        lines.push(stream.url.replace(/[\r\n]/g, ""));
      }
    }
    if (lines.length === 1) {
      setCatalogError("No stream URLs were included in this export, so an M3U playlist cannot be generated yet.");
      return;
    }
    const blob = new Blob([lines.join("\n") + "\n"], { type: "audio/x-mpegurl;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url; link.download = filename; link.click();
    URL.revokeObjectURL(url);
  };

  return <div className="app">
    <aside className="sidebar">
      <div className="brand"><div className="brand-mark"><Tv2 size={22}/></div><div><b>YACINE<span>TV</span></b><small>LIVE ENTERTAINMENT</small></div></div>
      <div className="side-label">MENU</div>
      <nav>{nav.map(item => <button key={item.id} className={active === item.id ? "nav-item active" : "nav-item"} onClick={() => setActive(item.id)}><item.icon size={18}/>{item.label}{item.id === "favorites" && state.favorites.length > 0 && <em>{state.favorites.length}</em>}</button>)}</nav>
      <div className="sidebar-bottom"><div className="side-label">SYSTEM</div><button className={active === "settings" ? "nav-item active" : "nav-item"} onClick={() => setActive("settings")}><Settings size={18}/>Settings</button><div className="connection"><span className="live-dot"/> Provider connection <b>{catalogError ? "Setup needed" : importedCatalog ? "Imported" : categories.length ? "Connected" : "Not configured"}</b></div><div className="profile"><div className="avatar">Y</div><div><b>Yacine TV</b><small>Web edition</small></div></div></div>
    </aside>
    <main className="main">
      <header className="topbar"><div className="breadcrumb">Workspace <ChevronRight size={14}/> <b>{sectionTitle}</b></div><div className="top-actions"><input ref={importInputRef} type="file" accept=".json,application/json" hidden onChange={importCatalogFile}/>{channels.some(channel => channel.streams?.length) && <button className="icon-btn" title="Download M3U playlist" aria-label="Download M3U playlist" onClick={() => downloadM3u()}><Download size={18}/></button>}<label className="searchbox"><Search size={17}/><input value={search} onChange={e => setSearch(e.target.value)} placeholder="Search channels…"/>{search && <button onClick={() => setSearch("")}><X size={14}/></button>}<kbd>⌘ K</kbd></label><button className="icon-btn" title="Refresh catalogue" onClick={() => void loadCatalog()} disabled={refreshing}>{refreshing ? <LoaderCircle className="spin" size={18}/> : <Activity size={18}/>}</button></div></header>
      <div className="content">
        {active === "settings" ? <section className="settings-page"><div className="eyebrow">PREFERENCES</div><h1>Settings</h1><p className="muted">Manage your local viewing preferences and provider connection.</p><div className="settings-card"><div className="settings-icon"><Upload/></div><div><b>Optional local catalogue import</b><p>You do not need a JSON file when a provider API is connected. This optional feature is only for importing a compatible catalogue backup stored on your device.</p><button className="btn btn-secondary" onClick={() => importInputRef.current?.click()}>Import optional backup</button></div></div><div className="settings-card"><div className="settings-icon"><Wifi/></div><div><b>Provider API</b><p>Configure an authorized server adapter using the deployment environment variables.</p><code>VITE_PROVIDER_API_BASE_URL</code></div><span className={catalogError ? "status-pill warn" : "status-pill"}>{catalogError ? "Needs setup" : "Checking"}</span></div><div className="settings-card"><div className="settings-icon"><ShieldCheck/></div><div><b>Privacy</b><p>Favorites and recently watched channels are stored locally in this browser.</p></div><span className="status-pill">Local only</span></div></section> :
        <>
          <section className="welcome"><div><div className="eyebrow"><span className="live-dot"/> YOUR LIVE TV HUB</div><h1>{active === "home" ? <>Entertainment, <span>all in one place.</span></> : sectionTitle}</h1><p>Discover your channels and jump straight into the action.</p></div><div className="welcome-art"><div className="art-ring ring-one"/><div className="art-ring ring-two"/><Tv2 size={78}/><span className="art-live">LIVE</span></div></section>
          {active === "home" && <section className="player-section"><div className="section-heading"><div><div className="eyebrow">NOW PLAYING</div><h2>Live player</h2></div>{selected && <span className="playing-label"><span className="live-dot"/> {selected.name}</span>}</div><Player source={currentSource} channelName={selected?.name} loading={loading} error={error} onRetry={() => selected && void play(selected)}/>{sources.length > 1 && <div className="source-row"><span>Available sources</span>{sources.map((s, i) => <button key={s.url} className={i === sourceIndex ? "source active" : "source"} onClick={() => setSourceIndex(i)}>{s.name || `Source ${i + 1}`}</button>)}</div>}</section>}
          {active === "categories" && <div className="category-strip">{categories.map(c => <button key={c.id} className={categoryFilter === c.id ? "category-chip selected" : "category-chip"} onClick={() => setCategoryFilter(categoryFilter === c.id ? "all" : c.id)}>{c.name}</button>)}</div>}
          <section className="catalog-section"><div className="section-heading"><div><div className="eyebrow">{active === "favorites" ? "YOUR COLLECTION" : active === "recent" ? "PICK UP WHERE YOU LEFT OFF" : "CHANNEL DIRECTORY"}</div><h2>{active === "home" ? "Browse channels" : sectionTitle} <span className="count">{visible.length}</span></h2></div><button className="text-btn" onClick={() => { setActive("live"); setCategoryFilter("all"); }}>View all <ChevronRight size={15}/></button></div>
            {catalogError ? <div className="empty-state"><CircleHelp size={30}/><h3>Connect your channel provider</h3><p>{catalogError}</p><p className="hint">This project starts with an empty catalogue rather than showing invented or placeholder channels. Add a server-side adapter for an API you are authorized to use.</p><button className="btn btn-primary" onClick={() => setActive("settings")}>View setup instructions</button></div> :
            visible.length === 0 ? <div className="empty-state"><Compass size={30}/><h3>{channels.length ? "Nothing here yet" : "Waiting for your channels"}</h3><p>{channels.length ? "Try another category or search term." : "When the authorized provider adapter is configured, your real categories and channels will appear here."}</p></div> :
            <div className="channel-grid">{visible.map(channel => <article className={selected?.id === channel.id ? "channel-card playing" : "channel-card"} key={channel.id}><button className="channel-main" onClick={() => void play(channel)}><div className="channel-logo">{channel.logo ? <img src={channel.logo} alt="" loading="lazy" onError={e => { e.currentTarget.style.display = "none"; }}/> : <Tv2 size={27}/>}</div><div className="channel-info"><b>{channel.name}</b><small>{currentCategory(channel.categoryId)}</small></div><span className="play-indicator"><MonitorPlay size={16}/></span></button><button className={state.favorites.includes(channel.id) ? "favorite favorited" : "favorite"} aria-label="Toggle favorite" onClick={() => toggle(channel.id)}><Heart size={16} fill={state.favorites.includes(channel.id) ? "currentColor" : "none"}/></button>{channel.streams?.length ? <button className="favorite" title="Download this channel as M3U" aria-label={"Download " + channel.name + " as M3U"} onClick={() => downloadM3u([channel], channel.name.replace(/[^a-z0-9_-]+/gi, "-") + ".m3u")}><Download size={15}/></button> : null}</article>)}</div>}
          </section>
        </>}
      </div>
      <footer><span>YACINE TV <i>•</i> WEB EDITION</span><span>Built for a better live TV experience</span></footer>
    </main>
  </div>;
}