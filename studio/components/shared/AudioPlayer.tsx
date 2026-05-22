"use client";

import { useRef, useState, useEffect } from "react";
import { Play, Pause, Volume2 } from "lucide-react";
import { Slider } from "@/components/ui/slider";
import { cn } from "@/lib/utils";

interface AudioPlayerProps {
  src: string;
  className?: string;
  compact?: boolean;
}

type SliderValue = number | readonly number[];

function toNum(v: SliderValue): number {
  if (typeof v === "number") return v;
  return (v as readonly number[])[0] ?? 0;
}

function formatTime(secs: number): string {
  const m = Math.floor(secs / 60);
  const s = Math.floor(secs % 60);
  return `${m}:${s.toString().padStart(2, "0")}`;
}

export function AudioPlayer({ src, className, compact = false }: AudioPlayerProps) {
  const audioRef = useRef<HTMLAudioElement>(null);
  const [playing, setPlaying] = useState(false);
  const [currentTime, setCurrentTime] = useState(0);
  const [duration, setDuration] = useState(0);
  const [volume, setVolume] = useState(0.8);

  useEffect(() => {
    const audio = audioRef.current;
    if (!audio) return;

    const onLoaded = () => setDuration(audio.duration || 0);
    const onTime = () => setCurrentTime(audio.currentTime);
    const onEnded = () => setPlaying(false);

    audio.addEventListener("loadedmetadata", onLoaded);
    audio.addEventListener("timeupdate", onTime);
    audio.addEventListener("ended", onEnded);
    return () => {
      audio.removeEventListener("loadedmetadata", onLoaded);
      audio.removeEventListener("timeupdate", onTime);
      audio.removeEventListener("ended", onEnded);
    };
  }, [src]);

  const togglePlay = () => {
    const audio = audioRef.current;
    if (!audio) return;
    if (playing) {
      audio.pause();
      setPlaying(false);
    } else {
      audio.play().then(() => setPlaying(true)).catch(console.error);
    }
  };

  const handleSeek = (val: SliderValue) => {
    const audio = audioRef.current;
    if (!audio) return;
    const t = toNum(val);
    audio.currentTime = t;
    setCurrentTime(t);
  };

  const handleVolume = (val: SliderValue) => {
    const audio = audioRef.current;
    if (!audio) return;
    const v = toNum(val);
    audio.volume = v;
    setVolume(v);
  };

  if (compact) {
    return (
      <div className={cn("flex items-center gap-2", className)}>
        <audio ref={audioRef} src={src} preload="metadata" />
        <button
          onClick={togglePlay}
          className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-indigo-500 text-white transition hover:bg-indigo-400"
        >
          {playing ? <Pause className="h-3 w-3" /> : <Play className="h-3 w-3 pl-0.5" />}
        </button>
        <div className="flex-1">
          <Slider
            value={[currentTime]}
            min={0}
            max={duration || 100}
            step={0.1}
            onValueChange={handleSeek}
            className="h-1"
          />
        </div>
        <span className="w-10 text-right text-xs tabular-nums text-zinc-500">
          {formatTime(currentTime)}
        </span>
      </div>
    );
  }

  return (
    <div
      className={cn(
        "flex items-center gap-4 rounded-lg border border-white/[0.06] bg-white/[0.03] p-4",
        className
      )}
    >
      <audio ref={audioRef} src={src} preload="metadata" />

      {/* Play/Pause */}
      <button
        onClick={togglePlay}
        className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-indigo-500 text-white shadow-md transition hover:bg-indigo-400"
      >
        {playing ? <Pause className="h-4 w-4" /> : <Play className="h-4 w-4 pl-0.5" />}
      </button>

      {/* Timeline */}
      <div className="flex min-w-0 flex-1 flex-col gap-1.5">
        <Slider
          value={[currentTime]}
          min={0}
          max={duration || 100}
          step={0.1}
          onValueChange={handleSeek}
        />
        <div className="flex justify-between text-xs tabular-nums text-zinc-500">
          <span>{formatTime(currentTime)}</span>
          <span>{formatTime(duration)}</span>
        </div>
      </div>

      {/* Volume */}
      <div className="flex items-center gap-2">
        <Volume2 className="h-4 w-4 shrink-0 text-zinc-500" />
        <Slider
          value={[volume]}
          min={0}
          max={1}
          step={0.01}
          onValueChange={handleVolume}
          className="w-20"
        />
      </div>
    </div>
  );
}
