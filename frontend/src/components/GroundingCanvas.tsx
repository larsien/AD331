"use client";

import { useEffect, useRef, useState } from "react";
import { ImageOff } from "lucide-react";
import { projectBox } from "@/lib/coordinate";
import type { GroundedBox, Severity } from "@/lib/types";

const SEVERITY_COLOR: Record<Severity, string> = {
  HIGH: "#ef4444",
  MED: "#f59e0b",
  LOW: "#22c55e",
};

interface Props {
  imageUrl: string | null;
  boxes: GroundedBox[];
  showBoxes: boolean;
  selectedIndex: number | null;
  onSelect: (index: number | null) => void;
}

interface Size {
  width: number;
  height: number;
}

export default function GroundingCanvas({
  imageUrl,
  boxes,
  showBoxes,
  selectedIndex,
  onSelect,
}: Props) {
  const containerRef = useRef<HTMLDivElement>(null);
  const [containerSize, setContainerSize] = useState<Size>({ width: 0, height: 0 });
  const [naturalSize, setNaturalSize] = useState<Size>({ width: 0, height: 0 });

  // Boxes re-project on every container resize — no spatial drift.
  useEffect(() => {
    const el = containerRef.current;
    if (!el) return;
    const ro = new ResizeObserver(() => {
      setContainerSize((prev) =>
        prev.width === el.clientWidth && prev.height === el.clientHeight
          ? prev
          : { width: el.clientWidth, height: el.clientHeight },
      );
    });
    ro.observe(el);
    return () => ro.disconnect();
  }, []);

  const ready =
    containerSize.width > 0 && naturalSize.width > 0 && naturalSize.height > 0;
  const selected = selectedIndex !== null ? boxes[selectedIndex] : undefined;

  return (
    <div
      ref={containerRef}
      className="relative h-[420px] w-full overflow-hidden rounded-xl border border-zinc-200 bg-zinc-100 sm:h-[540px]"
    >
      {imageUrl ? (
        <>
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img
            src={imageUrl}
            alt="Uploaded inspection"
            className="absolute inset-0 h-full w-full object-contain"
            onLoad={(e) =>
              setNaturalSize({
                width: e.currentTarget.naturalWidth,
                height: e.currentTarget.naturalHeight,
              })
            }
          />
          {ready && showBoxes && (
            <svg
              className="absolute inset-0 h-full w-full"
              viewBox={`0 0 ${containerSize.width} ${containerSize.height}`}
              preserveAspectRatio="none"
            >
              {boxes.map((box, i) => {
                const p = projectBox(
                  box,
                  naturalSize.width,
                  naturalSize.height,
                  containerSize.width,
                  containerSize.height,
                );
                const color = SEVERITY_COLOR[box.severity];
                const isSelected = selectedIndex === i;
                const label = `${box.label} · ${box.severity}`;
                const chipW = label.length * 6.4 + 14;
                const chipX = Math.min(p.x, Math.max(containerSize.width - chipW, 0));
                const chipY = p.y >= 24 ? p.y - 22 : p.y + 4;
                return (
                  <g
                    key={`${box.label}-${i}`}
                    className="cursor-pointer"
                    onMouseEnter={() => onSelect(i)}
                    onClick={() => onSelect(i)}
                  >
                    <title>{`${box.label} — [${box.box_2d.join(", ")}] — ${box.severity}`}</title>
                    <rect
                      x={p.x}
                      y={p.y}
                      width={Math.max(p.width, 0)}
                      height={Math.max(p.height, 0)}
                      fill={color + (isSelected ? "33" : "14")}
                      stroke={color}
                      strokeWidth={isSelected ? 3.5 : 2.5}
                      rx={4}
                    />
                    <rect x={chipX} y={chipY} width={chipW} height={20} rx={5} fill={color} />
                    <text
                      x={chipX + 7}
                      y={chipY + 14.5}
                      fill="#ffffff"
                      fontSize={11}
                      fontWeight={700}
                    >
                      {label}
                    </text>
                  </g>
                );
              })}
            </svg>
          )}
          {selected && (
            <div className="absolute bottom-3 left-3 max-w-xs rounded-lg border border-zinc-200 bg-white/95 px-3 py-2 shadow-card backdrop-blur">
              <div className="flex items-center gap-2">
                <span
                  className="h-2.5 w-2.5 rounded-full"
                  style={{ background: SEVERITY_COLOR[selected.severity] }}
                />
                <p className="text-sm font-semibold text-zinc-900">{selected.label}</p>
                <span
                  className="rounded-full px-2 py-0.5 text-[11px] font-bold text-white"
                  style={{ background: SEVERITY_COLOR[selected.severity] }}
                >
                  {selected.severity}
                </span>
              </div>
              <p className="mt-1 font-mono text-[11px] text-zinc-500">
                box_2d [{selected.box_2d.join(", ")}]
              </p>
            </div>
          )}
        </>
      ) : (
        <div className="flex h-full flex-col items-center justify-center gap-2 text-zinc-400">
          <ImageOff className="h-10 w-10" strokeWidth={1.5} />
          <p className="text-sm font-medium">No image yet</p>
          <p className="text-xs">Drop an inspection photo or load the demo image below.</p>
        </div>
      )}
    </div>
  );
}
