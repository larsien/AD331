import type { GroundedBox } from "./types";

/**
 * Coordinate projection — the fix for the #1 grounding bug (ai_prompt_log.md).
 *
 * The image is rendered with `object-fit: contain`, so the *rendered image
 * rect* inside the container is generally smaller than the container and
 * centered with letterbox margins. Box percentages must be taken of the
 * rendered rect (derived from natural vs client sizes), never of the
 * container itself.
 */

export interface Rect {
  x: number;
  y: number;
  width: number;
  height: number;
}

export function getRenderedImageRect(
  naturalWidth: number,
  naturalHeight: number,
  containerWidth: number,
  containerHeight: number,
): Rect {
  if (naturalWidth <= 0 || naturalHeight <= 0 || containerWidth <= 0 || containerHeight <= 0) {
    return { x: 0, y: 0, width: 0, height: 0 };
  }
  const scale = Math.min(containerWidth / naturalWidth, containerHeight / naturalHeight);
  const width = naturalWidth * scale;
  const height = naturalHeight * scale;
  return {
    x: (containerWidth - width) / 2,
    y: (containerHeight - height) / 2,
    width,
    height,
  };
}

/** Project a [0,1000] box ([ymin,xmin,ymax,xmax]) to container pixel rect. */
export function projectBox(
  box: GroundedBox,
  naturalWidth: number,
  naturalHeight: number,
  containerWidth: number,
  containerHeight: number,
): Rect {
  const r = getRenderedImageRect(naturalWidth, naturalHeight, containerWidth, containerHeight);
  const [ymin, xmin, ymax, xmax] = box.box_2d;
  return {
    x: r.x + (xmin / 1000) * r.width,
    y: r.y + (ymin / 1000) * r.height,
    width: ((xmax - xmin) / 1000) * r.width,
    height: ((ymax - ymin) / 1000) * r.height,
  };
}

/** Pixel corners in the same axis order as box_2d: [y, x, y2, x2]. */
export function projectBoxCorners(
  box: GroundedBox,
  naturalWidth: number,
  naturalHeight: number,
  containerWidth: number,
  containerHeight: number,
): [number, number, number, number] {
  const p = projectBox(box, naturalWidth, naturalHeight, containerWidth, containerHeight);
  return [p.y, p.x, p.y + p.height, p.x + p.width];
}
