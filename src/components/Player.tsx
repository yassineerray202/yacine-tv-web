import { useEffect, useRef, useState } from "react";
import Hls from "hls.js";
import * as dashjs from "dashjs";
import { AlertCircle, Maximize2, Play, RotateCcw, Volume2 } from "lucide-react";
import type { StreamSource } from "../types";

type Props = { source?: StreamSource; channelName?: string; loading: boolean; error?: string; onRetry: () => void };
export default function Player({ source, channelName, loading, error, onRetry }: Props) {
  const videoRef = useRef<HTMLVideoElement>(null);
  const [muted, setMuted] = useState(false);
  const [playbackError, setPlaybackError] = useState("");
  useEffect(() => {
    const video = videoRef.current;
    setPlaybackError("");
    if (!video || !source?.url) return;
    let hls: Hls | undefined;
    let dash: dashjs.MediaPlayerClass | undefined;
    const sourcePath = (() => { try { return new URL(source.url).pathname.toLowerCase(); } catch { return source.url.toLowerCase(); } })();
    const isDash = source.type === "dash" || sourcePath.endsWith(".mpd") || sourcePath.includes(".mpd/");
    if (isDash) {
      dash = dashjs.MediaPlayer().create();
      dash.initialize(video, source.url, false);
      dash.on(dashjs.MediaPlayer.events.ERROR, (event: { error?: { message?: string } }) => {
        setPlaybackError(event?.error?.message || "The MPEG-DASH stream could not be played. The source may have expired or be unavailable.");
      });
    } else if (Hls.isSupported()) {
      hls = new Hls({
        enableWorker: true,
        backBufferLength: 30,
        xhrSetup: (xhr) => {
          for (const [key, value] of Object.entries(source.headers || {})) {
            try { xhr.setRequestHeader(key, value); } catch { /* browsers forbid some headers such as User-Agent and Referer */ }
          }
        },
      });
      hls.loadSource(source.url); hls.attachMedia(video);
      hls.on(Hls.Events.ERROR, (_event, data) => {
        if (data.fatal) setPlaybackError(
          source.headers && Object.keys(source.headers).length
            ? "Playback failed. This source requires custom headers; browsers may block headers such as User-Agent or Referer. Try the exported M3U in VLC or another compatible player."
            : "The stream could not be played. It may have expired or the source may be unavailable."
        );
      });
    } else if (video.canPlayType("application/vnd.apple.mpegurl")) video.src = source.url;
    else setPlaybackError("HLS playback is not supported by this browser.");
    return () => { hls?.destroy(); dash?.reset(); video.pause(); video.removeAttribute("src"); video.load(); };
  }, [source?.url, JSON.stringify(source?.headers || {})]);
  const fullscreen = () => { const el = videoRef.current; if (el?.requestFullscreen) void el.requestFullscreen(); };
  const message = error || playbackError;
  return <section className="player-shell">
    <div className="player-video">
      <video ref={videoRef} controls playsInline muted={muted} />
      {(!source || loading || message) && <div className="player-overlay">
        {loading ? <><span className="spinner" /><p>Connecting to stream…</p></> : message ? <><AlertCircle size={30}/><p>{message}</p><button className="btn btn-primary" onClick={onRetry}><RotateCcw size={15}/> Try again</button></> : <><Play size={34}/><p>Select a channel to start watching</p></>}
      </div>}
      <div className="player-top"><span className="live-dot"/> LIVE <span className="player-channel">{channelName || "No channel selected"}</span><button aria-label="Fullscreen" onClick={fullscreen}><Maximize2 size={17}/></button></div>
      <button className="mute-btn" onClick={() => setMuted(v => !v)} aria-label="Toggle mute"><Volume2 size={17}/>{muted ? "Muted" : "Audio"}</button>
    </div>
  </section>;
}