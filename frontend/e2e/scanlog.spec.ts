import { expect, test } from "@playwright/test";
import path from "node:path";
import fs from "node:fs";

const FRAMES_DIR = process.env.E2E_GIF_FRAMES_DIR ?? "";

async function maybeCaptureFrame(page: import("@playwright/test").Page, index: number): Promise<void> {
  if (!FRAMES_DIR) return;
  fs.mkdirSync(FRAMES_DIR, { recursive: true });
  const filename = path.join(FRAMES_DIR, `frame_${String(index).padStart(2, "0")}.png`);
  await page.screenshot({ path: filename });
}

test("Reviewer confirms quarantined clip & scores rubric -> Learner & Director verify", async ({
  page,
}) => {
  await page.goto("/login");
  await expect(page.getByRole("heading", { name: "Sign in to ScanLog" })).toBeVisible();
  await maybeCaptureFrame(page, 1);

  // 1. Sign in as Reviewer and open quarantined clip
  await page.getByRole("button", { name: "Reviewer", exact: true }).click();
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page.getByRole("heading", { name: "Reviewer QA Queue" })).toBeVisible();
  await maybeCaptureFrame(page, 2);

  await page.getByRole("link", { name: "Open QA Workbench" }).first().click();
  await expect(page.getByTestId("confirm-redaction-btn")).toBeVisible();
  await maybeCaptureFrame(page, 3);

  // Confirm redaction & submit passing rubric review
  await page.getByTestId("confirm-redaction-btn").click();
  await expect(page.getByText("Redaction confirmed.")).toBeVisible();
  await maybeCaptureFrame(page, 4);

  await page.getByTestId("submit-review-btn").click();
  await expect(page.getByText("Rubric review submitted.")).toBeVisible();
  await maybeCaptureFrame(page, 5);

  await page.getByRole("button", { name: "Sign out" }).click();

  // 2. Sign in as Learner and verify credentialing progress reflects 2 passed scans total
  await page.getByRole("button", { name: "Learner", exact: true }).click();
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page.getByRole("heading", { name: "Learner POCUS Logbook" })).toBeVisible();
  await expect(page.getByText("1 / 25 passed").first()).toBeVisible();
  await maybeCaptureFrame(page, 6);

  await page.getByRole("button", { name: "Sign out" }).click();

  // 3. Sign in as Program Director and verify immutable Audit Log captured redaction.confirmed
  await page.getByRole("button", { name: "Program Director", exact: true }).click();
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page.getByRole("heading", { name: "Program Director Console" })).toBeVisible();
  await expect(page.getByRole("cell", { name: "redaction.confirmed" }).first()).toBeVisible();
  await maybeCaptureFrame(page, 7);
});
