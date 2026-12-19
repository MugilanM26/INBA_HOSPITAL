# INBA Hospital Billing Module QA Report

## Summary

- **Test date:** 2026-11-07
- **Recommendation:** **PASS WITH ISSUES**
- **QA executions including responsive retests:** 32 total — 31 passed, 0 failed, 1 blocked
- **Scope:** Frontend-only demo Billing module at `http://127.0.0.1:5173/billing`
- **Environment:** Windows 11; integrated browser with Playwright automation; Node.js 26.13.0 and npm 11.20.0; Vite 6.4.5. npm commands were run through Python subprocess from `frontend/`.
- No backend, database, real patient data, or payment provider was used.

The Billing workflow, calculations, validation, invoice preview, PDF generation, and print-mode styling passed the available checks. The shared-header overflow found during the initial tablet test was fixed and all four requested viewport sizes passed retesting. The integrated browser did not expose a file-download event, so the browser-triggered download remains blocked from verification.

## Test results

| # | Test | Result | Evidence |
|---:|---|---|---|
| 1 | Billing route, page sections, and demo warnings | PASS | Invoice information, items, payment, live summary, preview, and demo/training notices rendered. |
| 2 | Patient required before print/PDF | PASS | Both actions disabled before a patient is selected. |
| 3 | Default line amounts and totals | PASS | Line totals include INR 300.00 and INR 700.00; subtotal INR 2,500.00 less INR 200.00 discount equals INR 2,300.00. |
| 4 | Select each fictional demo patient | PASS | All four selections updated the patient card, live summary, and invoice preview. |
| 5 | Patient ID, age, gender, and phone details | PASS | ID, age/gender, and fictional phone number matched each of the four demo records. |
| 6 | Invoice date and demo invoice number | PASS | Date `2026-11-07` produced `DEMO-20261107-001` in the form and preview. |
| 7 | Quantity and decimal unit-price calculation | PASS | Quantity 3 at INR 99.50 yielded INR 298.50 and updated the subtotal immediately. |
| 8 | Add, categorize, and remove an item | PASS | Added item recalculated totals; removal restored the prior subtotal. |
| 9 | Category update in invoice preview | PASS | Changing an item category to `Other Services` updated the matching preview row. |
| 10 | Blank description and no-item validation | PASS | Empty descriptions and removing all rows blocked invoice actions and showed validation. |
| 11 | Zero, negative, and fractional quantity | PASS | Values `0`, `-1`, and `1.5` were rejected and marked invalid. |
| 12 | Negative unit price | PASS | Negative price was marked invalid and blocked invoice actions. |
| 13 | Discount boundaries and precision | PASS | No/fixed/equal/excess/negative/decimal discounts tested. Excess discount was invalid; equal discount produced a zero total; totals never went negative. |
| 14 | Payment calculations | PASS | No payment, partial, fully paid, excess/change, and negative payment were tested. Excess INR 200.00 displayed as change due; negative amount was invalid. |
| 15 | Cash, UPI, and Card options | PASS | Each method updated the live summary and invoice preview. |
| 16 | Invoice preview content | PASS | Demo notice, patient details, date, invoice number, items, totals, and loaded hospital logo were present. |
| 17 | Browser-triggered PDF download | BLOCKED | Clicking completed without a Billing UI error, but the integrated browser emitted no download event or accessible file path. No browser-download success is claimed. |
| 18 | Generated PDF structure and content | PASS | The existing PDF generator produced a valid PDF with A4 MediaBox dimensions, embedded JPEG logo, demo warning, patient, items, and expected totals. One-page sample output: 171,749 bytes. |
| 19 | PDF pagination and long item descriptions | PASS | A 30-item fictional invoice generated 3 A4 pages; all 30 item identifiers and the demo warning were present. Output: 195,483 bytes. |
| 20 | Print button action | PASS | With `window.print` intercepted by a test spy, the action invoked it once. No physical printer was used. |
| 21 | Print media layout | PASS | Browser print media hid the sidebar, topbar, global demo notice, billing form, and preview heading/actions while retaining the invoice. Source CSS specifies A4 portrait with 12 mm margins. |
| 22 | Responsive desktop, 1920 × 1080 | PASS | Document width 1,905 px; no horizontal overflow. |
| 23 | Responsive laptop, 1366 × 768 | PASS | Document width 1,351 px; no horizontal overflow. |
| 24 | Responsive tablet, 768 × 1024 | PASS (retested) | After the shared-header fix, document width is 753 px and right-side header controls end at x=729. No horizontal overflow. |
| 25 | Responsive mobile, 390 × 844 | PASS | Document width 375 px; no horizontal overflow. Billing form and preview action controls remained within the viewport. |
| 26 | Existing dashboard and Patients routes | PASS | Dashboard and Patients placeholder routes rendered after navigating away from Billing. |
| 27 | Browser console/runtime errors | PASS | No page errors or console errors observed during the exercised flows. |

## PDF and print details

PDF generation was tested separately from browser downloading by invoking the current PDF generator in a Node-based test harness and supplying the existing local logo through a mocked fetch/FileReader environment. The generated default invoice was checked for:

- `%PDF` signature and A4 page dimensions (approximately 595.28 × 841.89 pt).
- Hospital name and embedded JPEG logo.
- `DEMO-20261107-001` and `DEMO – NOT A REAL BILL`.
- Fictional patient and all four default items.
- INR 2,500.00 subtotal, INR 200.00 discount, INR 2,300.00 grand total, INR 1,000.00 paid, and INR 1,300.00 due.

The generated files were temporary and removed after inspection. This validates PDF generation and content, not the integrated browser's download handling. The browser print action was intercepted to avoid opening a physical printer flow; the native print dialog and final browser-produced print pages were not manually inspected.

## Bugs and fixes

- Root cause: at viewport widths up to 900 px, the topbar hid its date but retained a 190 px search field. At 768 px, the fixed-width search plus profile/notification controls exceeded the available header content width, pushing `.topbar__right` 20 px past the viewport.
- Fix: reduced the search field width to 130 px in the existing `@media (max-width: 900px)` rule in `frontend/src/styles/index.css`. The existing mobile breakpoint still overrides this width for phones; desktop styles remain unchanged.
- Retested with stable browser viewport measurements: 1920 × 1080 (document 1905 px), 1366 × 768 (1351 px), 768 × 1024 (753 px), and 390 × 844 (375 px). All passed with no horizontal scrolling. At 768 px, Billing patient/quantity inputs, header search, and Patients/Billing navigation were also exercised successfully.
- No Billing calculations or backend files were modified.
- Browser PDF download could not be confirmed because the available browser automation did not provide a download event or file handle. The direct PDF-generation checks passed.

## Build and type checks

Commands were executed via Python subprocess using `D:\nodejs\npm.cmd` from `D:\1.Office\INBA_HOSPITAL\frontend`:

- `npm run typecheck` — **PASS** (`tsc --noEmit` and `tsc --noEmit -p tsconfig.node.json`).
- `npm run build` — **PASS** (includes typecheck; Vite production build completed successfully).

## Evidence and limitations

- Evidence consists of browser assertions, console/runtime error collection, viewport/document measurements, print-media computed styles, and inspected generated PDF bytes/content.
- No screenshot file was saved by the available browser tooling.
- The integrated browser's actual download destination and native print dialog could not be inspected.
- Browser PDF download/native print-dialog verification remains blocked by integrated browser limitations, as noted above.

## Final recommendation

**PASS WITH ISSUES.** The Billing feature and all four requested viewport sizes passed, including the tablet overflow fix. Verify browser download/native print behavior in an environment that exposes downloaded files and print previews before treating those browser-level paths as fully end-to-end verified.
