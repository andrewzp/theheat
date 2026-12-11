import test from "node:test"
import assert from "node:assert/strict"
import { readFileSync, writeFileSync } from "node:fs"
import { pathToFileURL } from "node:url"

test("NOAA coastal chart and wording stay bound to the selected draft at desktop and mobile widths", {
  skip: process.env.THEHEAT_GIST_HAZARD_JOURNEY_FAMILIES !== "coastal"
    || !process.env.THEHEAT_GIST_HAZARD_JOURNEY_CONFIG,
}, async () => {
  const config = JSON.parse(readFileSync(process.env.THEHEAT_GIST_HAZARD_JOURNEY_CONFIG, "utf8"))
  assert.deepEqual(config.families, ["coastal"])
  const { chromium } = await import(pathToFileURL(config.playwright).href)
  const browser = await chromium.launch({ executablePath: config.chromium, headless: true,
    args: ["--disable-background-networking", "--disable-component-update", "--no-first-run"] })
  const report = { scope: "invented_coastal_journey", actual_handlers: true, actual_python_png: true,
    source_or_platform_calls: 0, widths: [], page_errors: [], refused_requests: [] }
  try {
    for (const width of [1280, 390, 320]) {
      const context = await browser.newContext({ viewport: { width, height: 900 } })
      const page = await context.newPage()
      page.on("pageerror", error => report.page_errors.push(String(error)))
      await context.route("**/*", route => {
        const url = new URL(route.request().url())
        if (url.origin !== config.origin) {
          report.refused_requests.push(url.origin)
          return route.abort()
        }
        return route.continue()
      })
      const control = async () => (await (await page.request.get(`${config.origin}/api/fixture-control`)).json())
      const command = async data => assert.ok((await page.request.post(`${config.origin}/api/fixture-control`, { data })).ok())
      const saved = async (id = "invented-coastal") => (await control()).state.drafts.find(draft => draft.id === id)
      const press = async locator => { await locator.focus(); await page.keyboard.press("Enter") }
      const action = async locator => {
        const marker = page.locator("#journey-actions")
        const before = Number(await marker.getAttribute("data-count"))
        await press(locator)
        await page.waitForFunction(count => Number(document.querySelector("#journey-actions").dataset.count) > count, before)
        return { ok: (await marker.getAttribute("data-ok")) === "true", code: await marker.getAttribute("data-code") }
      }
      const select = async (text, id) => {
        await press(page.locator(".queue-item").filter({ hasText: text }))
        await page.waitForFunction(expected => document.querySelector("#journey-selected").dataset.draftId === expected, id)
      }
      await command({ action: "reset" })
      await command({ action: "clock", family: "coastal", when: "current" })
      await page.clock.setFixedTime(new Date("2026-11-13T07:30:00Z"))
      await page.goto(config.origin, { waitUntil: "networkidle" })
      await select(/2\.1 m above/, "invented-coastal")
      const panel = page.getByRole("region", { name: "Saved-source graphic preview", exact: true })
      const image = panel.locator(".graphic-preview-figure > img")
      const preview = async () => {
        await press(panel.getByRole("button", { name: /^(Preview graphic|Rebuild preview)$/ }))
        await image.waitFor()
        await page.waitForFunction(() => document.querySelector(".graphic-preview-figure > img")?.naturalWidth === 1200)
      }
      await preview()
      assert.match(await panel.innerText(), /Observed gauge and same-time predicted tide/)
      const description = await image.getAttribute("alt")
      assert.match(description, /2026-11-13 07:24 UTC/)
      assert.match(description, /NOAA Tides & Currents gauge \(preliminary\)/)
      assert.match(description, /same-time predicted tide/)
      assert.match(description, /relative to mean lower low water/)
      assert.match(description, /2\.100 m above prediction/)
      const opener = panel.getByRole("button", { name: "View full size", exact: true })
      await press(opener)
      const dialog = page.locator("dialog.graphic-full-size[open]")
      await dialog.waitFor()
      await page.waitForFunction(() => document.querySelector("dialog[open] img")?.naturalWidth === 1200)
      assert.equal(await page.evaluate(() => document.activeElement?.textContent), "Close full-size image")
      assert.equal(await dialog.locator("img").getAttribute("alt"), description)
      const full = await dialog.locator("img").boundingBox()
      assert.ok(Math.abs(full.width - Math.min(width, 1200)) <= 2, JSON.stringify({ width, full }))
      await page.screenshot({ path: `${config.screens}/${width}-full-size.png` })
      await page.keyboard.press("Escape")
      await dialog.waitFor({ state: "detached" })
      assert.equal(await page.evaluate(() => document.activeElement?.textContent), "View full size")

      const original = await saved()
      assert.ok((await action(panel.getByRole("button", { name: "Attach graphic", exact: true }))).ok)
      const attached = await saved()
      assert.equal(attached.content_revision, original.content_revision + 1)
      assert.equal(attached.media_attachment.description.delivery_text, description)
      const review = async () => {
        await preview()
        const checkbox = panel.getByRole("checkbox", { name: /I checked the exact text, image, X image description and source details/ })
        const button = panel.getByRole("button", { name: "Record joint review", exact: true })
        await checkbox.waitFor()
        assert.equal(await button.isDisabled(), true)
        await checkbox.focus()
        await page.keyboard.press("Space")
        assert.ok((await action(button)).ok)
        assert.equal((await saved()).review_binding.kind, "human_media")
      }
      await review()

      await select(/about 7 ft above/, "invented-coastal-secondary")
      await image.waitFor({ state: "detached" })
      assert.equal((await saved("invented-coastal-secondary")).media_attachment, undefined)
      await select(/2\.1 m above/, "invented-coastal")
      const startEdit = async () => {
        await press(page.getByRole("button", { name: "Edit", exact: true }))
        const field = page.getByLabel("Edit draft text", { exact: true })
        await field.waitFor()
        return field
      }
      const saveEdit = async () => {
        assert.ok((await action(page.getByRole("button", { name: "Save", exact: true }))).ok)
        await page.getByRole("button", { name: "Edit", exact: true }).waitFor()
      }
      const field = await startEdit()
      await field.focus()
      await page.keyboard.press("ControlOrMeta+A")
      await page.keyboard.insertText(original.text.replace("2.1 m above", "9 m above"))
      await saveEdit()
      const changed = await saved()
      assert.equal(changed.review_binding, undefined)
      assert.deepEqual(changed.media_attachment, attached.media_attachment)
      await preview()
      assert.equal(await panel.getByRole("button", { name: "Record joint review", exact: true }).count(), 0)
      assert.deepEqual((await control()).dispatches, [])

      const editor = await startEdit()
      await editor.focus()
      await page.keyboard.press("ControlOrMeta+A")
      await page.keyboard.insertText(original.text)
      await saveEdit()
      assert.equal((await saved()).review_binding, undefined)
      await review()
      const approvedButton = page.getByRole("button", { name: "Approve + Post", exact: true })
      await approvedButton.waitFor()
      await command({ action: "clock", family: "coastal", when: "expired" })
      const before = await control()
      assert.deepEqual(await action(approvedButton), { ok: false, code: "coastal_source_review_required" })
      assert.equal((await control()).writes, before.writes)
      assert.deepEqual((await control()).dispatches, [])

      await page.clock.setFixedTime(new Date("2026-11-13T14:00:00Z"))
      await page.reload({ waitUntil: "networkidle" })
      await select(/2\.1 m above/, "invented-coastal")
      await preview()
      assert.match(await panel.innerText(), /Current gauge reading required/)
      assert.equal(await panel.getByRole("button", { name: "Record joint review", exact: true }).count(), 0)
      assert.equal(await panel.getByRole("button", { name: "Attach graphic", exact: true }).count(), 0)

      await page.clock.setFixedTime(new Date("2026-11-13T07:30:00Z"))
      await command({ action: "clock", family: "coastal", when: "current" })
      await page.reload({ waitUntil: "networkidle" })
      await select(/2\.1 m above/, "invented-coastal")
      assert.ok((await action(approvedButton)).ok)
      const final = await control(), approved = await saved()
      assert.deepEqual(final.dispatches.map(dispatch => dispatch.inputs), [{ mode: "manual_tweet", text_source: "state",
        draft_id: approved.id, publish_intent_id: approved.publish_intent_id }])
      assert.deepEqual(final.refused, [])
      const overflow = await page.evaluate(() => document.documentElement.scrollWidth - innerWidth)
      assert.ok(overflow <= 1, JSON.stringify({ width, overflow }))
      report.widths.push({ width, full_width: Math.round(full.width), attached_png_sha256: attached.media_attachment.image.png_sha256,
        draft_switch_cleared_image: true, unsupported_edit_revoked_review: true, expired_approval_refused: true,
        dispatches_recorded_by_fixture: 1, horizontal_overflow: overflow })
      await context.close()
    }
    assert.deepEqual(report.page_errors, [])
    assert.deepEqual(report.refused_requests, [])
  } catch (error) {
    report.failure = String(error)
    for (const context of browser.contexts()) for (const page of context.pages()) {
      writeFileSync(`${config.screens}/failure.txt`, await page.locator("body").innerText())
      await page.screenshot({ path: `${config.screens}/failure.png`, fullPage: true })
    }
    throw error
  } finally {
    await browser.close()
    writeFileSync(config.result, JSON.stringify(report, null, 2) + "\n", { flag: "wx" })
  }
})
