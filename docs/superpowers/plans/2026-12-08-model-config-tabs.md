# Model Config Tabs Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Split model configuration into supplier management and per-function default model tabs, with readable protocol options.

**Architecture:** Keep the backend provider contract unchanged. Add pure frontend helpers for supplier grouping and protocol metadata, then refactor `ModelPanel` into two internal views that reuse the existing provider editor and model APIs.

**Tech Stack:** React 18, TypeScript, Vitest, existing FastAPI provider API.

**Spec:** `docs/superpowers/specs/2026-12-08-model-config-tabs-design.md`

## Global Constraints

- Do not change provider storage or model adapter protocols.
- Persist defaults through the existing `PATCH /api/providers/{id}` endpoint.
- Keep all labels and controls keyboard accessible.
- Preserve the current supplier editor behavior for multi-capability creation.

## Review Focus

- Supplier groups with one route must not duplicate in the supplier list.
- Switching a default must not lose the currently selected model in the editor.
- Protocol labels must remain unambiguous when several OpenAI protocols appear.
- Mobile layouts must keep tabs, supplier actions, and default selectors usable.
- Existing browser tests that locate “添加供应商” must still pass.

---

### Task 1: Add frontend grouping and protocol helpers

**Files:**
- Modify: `frontend/src/utils.ts`
- Test: `frontend/src/utils.test.ts`

**Interfaces:**
- Produces: `groupProviderConfigs(providers: ProviderConfig[]): ProviderConfig[][]`
- Produces: `protocolOptionsForCapability(capability: ModelCapability): ProtocolOption[]`
- Produces: `protocolLabel(value: string): string`

- [ ] Step 1: Write failing tests for supplier grouping and protocol labels.
- [ ] Step 2: Run `npm test -- --run src/utils.test.ts`; expect missing exports.
- [ ] Step 3: Implement the helpers with capability-safe protocol metadata.
- [ ] Step 4: Run the same test command; expect all tests to pass.

### Task 2: Split ModelPanel into two sub-tabs

**Files:**
- Modify: `frontend/src/components/ModelPanel.tsx`

**Interfaces:**
- Consumes: helpers from Task 1.
- Produces: internal tabs `providers` and `defaults`.

- [ ] Step 1: Add tab state and accessible tab buttons.
- [ ] Step 2: Render the supplier tab with grouped supplier rows and existing actions.
- [ ] Step 3: Render the defaults tab with one model selector per capability.
- [ ] Step 4: Route default selection through the existing provider-default update.
- [ ] Step 5: Use readable protocol labels in the supplier editor.

### Task 3: Style and verify

**Files:**
- Modify: `frontend/src/styles.css`
- Modify: `scripts/e2e_smoke.py` if selectors need the new tab flow.

- [ ] Step 1: Add tab, supplier summary, and default-row styles for desktop and mobile.
- [ ] Step 2: Run `npm test` and `npm run build`.
- [ ] Step 3: Run focused Playwright checks at 1440px and 390px.
- [ ] Step 4: Verify no horizontal overflow or clipped labels.
