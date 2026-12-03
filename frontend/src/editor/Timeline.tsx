import {
  AudioLines,
  Film,
  Image as ImageIcon,
  Minus,
  Plus,
  Type
} from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";

import { useEditor } from "./EditorProvider";
import type { TimelineClip } from "../types";

const TRACKS = [
  { id: "primary", label: "视频", icon: Film },
  { id: "text", label: "文字", icon: Type },
  { id: "audio", label: "音频", icon: AudioLines }
] as const;

interface DragState {
  clipId: string;
  originX: number;
  originalStart: number;
  offset: number;
}

export function Timeline() {
  const editor = useEditor();
  const [scale, setScale] = useState(64);
  const [drag, setDrag] = useState<DragState | null>(null);
  const laneRef = useRef<HTMLDivElement>(null);
  const clips = editor.project?.clips ?? [];
  const width = Math.max(900, editor.totalDuration * scale + 160);
  const ticks = useMemo(() => {
    const step = scale < 40 ? 10 : scale < 80 ? 5 : 2;
    const values: number[] = [];
    for (let value = 0; value <= Math.max(30, editor.totalDuration + 10); value += step) {
      values.push(value);
    }
    return values;
  }, [editor.totalDuration, scale]);

  useEffect(() => {
    if (!drag) return;
    function move(event: PointerEvent) {
      setDrag((current) =>
        current
          ? { ...current, offset: (event.clientX - current.originX) / scale }
          : null
      );
    }
    function up() {
      setDrag((current) => {
        if (current) {
          const nextStart = Math.max(0, current.originalStart + current.offset);
          void editor.updateClip(current.clipId, { start_time: nextStart });
        }
        return null;
      });
    }
    window.addEventListener("pointermove", move);
    window.addEventListener("pointerup", up, { once: true });
    return () => {
      window.removeEventListener("pointermove", move);
      window.removeEventListener("pointerup", up);
    };
  }, [drag, editor, scale]);

  function setPlayheadFromEvent(event: React.MouseEvent<HTMLDivElement>) {
    const box = event.currentTarget.getBoundingClientRect();
    editor.setPlayhead((event.clientX - box.left) / scale);
  }

  return (
    <section className="timeline-panel" aria-label="时间轴">
      <div className="timeline-toolbar">
        <div>
          <strong>时间轴</strong>
          <span>{clips.length} 个片段</span>
        </div>
        <button
          className="button button-quiet"
          type="button"
          onClick={() => void editor.addTextClip()}
        >
          <Type size={15} />
          添加文字
        </button>
        <div className="timeline-zoom">
          <button
            className="icon-button"
            type="button"
            title="缩小时间轴"
            aria-label="缩小时间轴"
            onClick={() => setScale((value) => Math.max(24, value - 8))}
          >
            <Minus size={15} />
          </button>
          <span>{scale}px/s</span>
          <button
            className="icon-button"
            type="button"
            title="放大时间轴"
            aria-label="放大时间轴"
            onClick={() => setScale((value) => Math.min(160, value + 8))}
          >
            <Plus size={15} />
          </button>
        </div>
      </div>

      <div className="timeline-scroll">
        <div className="timeline-content" style={{ width }}>
          <div className="timeline-ruler-row">
            <span className="track-label" />
            <div className="timeline-ruler" onClick={setPlayheadFromEvent}>
              {ticks.map((tick) => (
                <span
                  key={tick}
                  className="ruler-tick"
                  style={{ left: tick * scale }}
                >
                  {tick}s
                </span>
              ))}
            </div>
          </div>

          {TRACKS.map((track) => {
            const Icon = track.icon;
            return (
              <div className="timeline-row" key={track.id}>
                <span className="track-label">
                  <Icon size={14} />
                  {track.label}
                </span>
                <div
                  className="track-lane"
                  ref={track.id === "primary" ? laneRef : undefined}
                  onClick={setPlayheadFromEvent}
                >
                  {clips
                    .filter((clip) => clip.track === track.id)
                    .map((clip) => {
                      const dragging = drag?.clipId === clip.id ? drag.offset : 0;
                      const left = (clip.start_time + dragging) * scale;
                      return (
                        <button
                          key={clip.id}
                          className={`timeline-clip clip-${track.id} ${
                            editor.selectedClip?.id === clip.id ? "is-selected" : ""
                          }`}
                          style={{
                            left,
                            width: Math.max(12, clip.duration * scale)
                          }}
                          type="button"
                          title={clip.name}
                          onPointerDown={(event) => {
                            event.preventDefault();
                            editor.selectClip(clip.id);
                            setDrag({
                              clipId: clip.id,
                              originX: event.clientX,
                              originalStart: clip.start_time,
                              offset: 0
                            });
                          }}
                        >
                          <ClipGlyph clip={clip} />
                          <span>{clip.track === "text" ? clip.text : clip.name}</span>
                        </button>
                      );
                    })}
                </div>
              </div>
            );
          })}

          <div
            className="timeline-playhead"
            style={{ left: `calc(88px + ${editor.playhead * scale}px)` }}
          />
        </div>
      </div>
    </section>
  );
}

function ClipGlyph({ clip }: { clip: TimelineClip }) {
  if (clip.track === "text") return <Type size={11} />;
  if (clip.track === "audio") return <AudioLines size={11} />;
  return clip.kind === "video" ? <Film size={11} /> : <ImageIcon size={11} />;
}
