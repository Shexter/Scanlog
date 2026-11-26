import { mount } from "@vue/test-utils";
import { describe, expect, it, vi } from "vitest";
import ClipViewer, { type EditableRedactionBox } from "../components/ClipViewer.vue";

function stubCanvasRect(canvas: Element): void {
  vi.spyOn(canvas, "getBoundingClientRect").mockReturnValue({
    left: 0,
    top: 0,
    width: 200,
    height: 100,
    right: 200,
    bottom: 100,
    x: 0,
    y: 0,
    toJSON: () => ({}),
  });
}

describe("ClipViewer component (scrubber, redaction canvas, and markers)", () => {
  it("steps frames and seeks when clicking a timestamped feedback marker", async () => {
    const wrapper = mount(ClipViewer, {
      props: {
        videoUrl: "/api/media/signed/?token=demo",
        boxes: [],
        editable: false,
        durationMs: 3000,
        frameCount: 30,
        markers: [{ id: "m-1", timestamp_ms: 1500, label: "Check pleural line" }],
      },
    });

    await wrapper.find("[data-testid='step-next']").trigger("click");
    const stepEmits = wrapper.emitted("timeChange");
    expect(stepEmits?.[0]).toEqual([100]);

    await wrapper.find("[data-testid='marker-m-1']").trigger("click");
    expect(wrapper.emitted("selectMarker")?.[0]).toEqual(["m-1", 1500]);
    expect(wrapper.emitted("timeChange")?.at(-1)).toEqual([1500]);
  });

  it("draws, moves, and deletes normalized redaction boxes when editable is true", async () => {
    const initialBoxes: EditableRedactionBox[] = [];
    const wrapper = mount(ClipViewer, {
      props: {
        videoUrl: "/api/media/signed/?token=demo",
        boxes: initialBoxes,
        editable: true,
        durationMs: 2000,
        frameCount: 20,
        markers: [],
      },
    });

    const canvas = wrapper.find("[data-testid='redaction-canvas']");
    stubCanvasRect(canvas.element);

    // 1. Draw a box from (40, 10) to (120, 40) on 200x100 canvas -> x=0.2, y=0.1, w=0.4, h=0.3
    await canvas.trigger("pointerdown", { clientX: 40, clientY: 10 });
    await canvas.trigger("pointermove", { clientX: 120, clientY: 40 });
    await canvas.trigger("pointerup", { clientX: 120, clientY: 40 });

    const firstEmit = wrapper.emitted("update:boxes")?.[0]?.[0] as EditableRedactionBox[];
    expect(firstEmit).toHaveLength(1);
    expect(firstEmit[0]).toMatchObject({
      x: 0.2,
      y: 0.1,
      width: 0.4,
      height: 0.3,
      source: "manual",
    });

    // Feed updated boxes back as controlled prop
    await wrapper.setProps({ boxes: firstEmit });

    // 2. Drag inside the box from (60, 20) to (80, 25) -> dx=+0.1, dy=+0.05 -> x=0.3, y=0.15
    await canvas.trigger("pointerdown", { clientX: 60, clientY: 20 });
    await canvas.trigger("pointermove", { clientX: 80, clientY: 25 });
    await canvas.trigger("pointerup", { clientX: 80, clientY: 25 });

    const movedEmit = wrapper.emitted("update:boxes")?.[1]?.[0] as EditableRedactionBox[];
    expect(movedEmit[0]?.x).toBeCloseTo(0.3, 3);
    expect(movedEmit[0]?.y).toBeCloseTo(0.15, 3);

    await wrapper.setProps({ boxes: movedEmit });

    // 3. Delete selected box via toolbar button
    await wrapper.find("[data-testid='delete-selected-box']").trigger("click");
    const deletedEmit = wrapper.emitted("update:boxes")?.[2]?.[0] as EditableRedactionBox[];
    expect(deletedEmit).toEqual([]);
  });

  it("blocks drawing or deleting boxes when editable is false", async () => {
    const wrapper = mount(ClipViewer, {
      props: {
        videoUrl: "/api/media/signed/?token=demo",
        boxes: [{ x: 0.1, y: 0.1, width: 0.3, height: 0.1, source: "ocr" }],
        editable: false,
        durationMs: 2000,
        frameCount: 20,
        markers: [],
      },
    });

    const canvas = wrapper.find("[data-testid='redaction-canvas']");
    stubCanvasRect(canvas.element);

    await canvas.trigger("pointerdown", { clientX: 10, clientY: 10 });
    await canvas.trigger("pointermove", { clientX: 90, clientY: 40 });
    await canvas.trigger("pointerup", { clientX: 90, clientY: 40 });

    expect(wrapper.emitted("update:boxes")).toBeUndefined();
    expect(wrapper.find("[data-testid='delete-selected-box']").exists()).toBe(false);
  });
});
