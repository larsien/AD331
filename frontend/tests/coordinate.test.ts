import { describe, expect, it } from "vitest";
import {
  getRenderedImageRect,
  projectBox,
  projectBoxCorners,
} from "../src/lib/coordinate";
import type { GroundedBox } from "../src/lib/types";

const box: GroundedBox = {
  label: "Test",
  box_2d: [100, 200, 500, 600], // [ymin, xmin, ymax, xmax]
  severity: "MED",
};

describe("getRenderedImageRect (object-fit: contain)", () => {
  it("fills the container when aspects match", () => {
    expect(getRenderedImageRect(1000, 1000, 500, 500)).toEqual({
      x: 0,
      y: 0,
      width: 500,
      height: 500,
    });
  });

  it("centers with letterbox margins when aspects differ", () => {
    // 16:9 image in a square container: 800×450 rendered, 175px top/bottom margins
    expect(getRenderedImageRect(1600, 900, 800, 800)).toEqual({
      x: 0,
      y: 175,
      width: 800,
      height: 450,
    });
  });
});

describe("projectBox (Test 5: responsive coordinate projection)", () => {
  it("maps [100,200,500,600] on 1000×1000 into 500×500 as corners [50,100,250,300]", () => {
    expect(projectBoxCorners(box, 1000, 1000, 500, 500)).toEqual([50, 100, 250, 300]);
    expect(projectBox(box, 1000, 1000, 500, 500)).toEqual({
      x: 100,
      y: 50,
      width: 200,
      height: 200,
    });
  });

  it("offsets by the letterbox margin instead of drifting (audit Bug 1)", () => {
    const fullFrame: GroundedBox = { label: "Full", box_2d: [0, 0, 1000, 1000], severity: "LOW" };
    expect(projectBox(fullFrame, 1600, 900, 800, 800)).toEqual({
      x: 0,
      y: 175,
      width: 800,
      height: 450,
    });
  });
});
