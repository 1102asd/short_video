# Multi-capability provider implementation plan

## Task 1: Lock backend grouping contract

- Add a failing provider API test for two routes sharing one `group_id`.
- Add `group_id` to provider storage and API read/create payloads.
- Backfill legacy rows during runtime schema upgrade.
- Verify provider CRUD and model listing tests.

## Task 2: Add frontend grouping helpers

- Add failing unit tests for provider group keys and capability protocol defaults.
- Implement the helpers without changing component behavior yet.

## Task 3: Redesign provider editor

- Replace the single-capability draft with a supplier draft containing capability
  routes.
- Add capability checkboxes, per-route protocol/model/default controls, and shared
  credential fields.
- Save create/update/delete operations per route under one supplier group.
- Keep automatic model discovery per route.

## Task 4: Verify end to end

- Run backend provider tests.
- Run frontend unit tests and production build.
- Start the app and verify the supplier form at desktop and mobile widths.
