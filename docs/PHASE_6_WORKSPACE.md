# Phase 6 — Unified Workspace UI/UX

**Branch:** `feature/phase-6`  
**Worktree:** `ResearchPilot-phase-6`  
**Base:** `feature/storm-complete` (Phase 4 complete)  
**Status:** Complete (frontend UX; API unchanged)

## Summary

Phase 6 unifies Research Studio, Writing Studio, and STORM Studio into one coherent workspace shell. Author corpus and style blueprint live in a **floating right rail** beside paper search; Collections sit **above** search results; left/right sidebars collapse to icons with show/hide toggles. No new backend agents or endpoints — review focus is `frontend/`.

## Goals

1. **One workspace shell** — left nav switches Research / Writing / STORM panels without separate page silos.
2. **Discovery + style on one surface** — search results, collections, author corpus, and style blueprint share Research Studio.
3. **Collapsible rails** — left workspace and right author tools collapse to icons; preference persisted in `localStorage`.
4. **Section visibility** — checkboxes (and bulk All/None) show/hide collection blocks and right-panel sections.
5. **Smarter paper picking** — Writing Studio “Add search/corpus papers” routes to Research Studio when nothing is selected.
6. **Author corpus reset** — clear author search, corpus selection, and style blueprint without a full page reload.

## User flow

```text
Left nav: Research Studio | Writing Studio | STORM Studio
                │
                ▼
Research Studio (default)
  main column: search → collections (above results) → paginated papers
  right rail: Author Corpus → matches → corpus papers → Style Blueprint
                │
                ├── Add papers to citation set → Writing Studio draft
                └── Open collection tabs → metadata / synthesis / chat

Writing Studio: citation set + paper blueprint + draft/revise
STORM Studio: perspectives → interviews → gaps / roadmap / mind map
```

## Architecture (frontend)

```text
┌─────────────────────────────────────────────────────────────────────┐
│  Header — brand, LLM badge, API docs link                           │
├──────────────┬──────────────────────────────────────┬───────────────┤
│ Left sidebar │  workspacePanels                     │ Right rail    │
│              │                                      │ (Research     │
│ Studios nav  │  feature-discovery | writing | storm │  Studio only) │
│ Collections  │                                      │               │
│   toggles    │  paper-search-layout                 │ Author tools  │
│ Right panel  │    main: search, collections,        │ + icon strip  │
│   toggles    │          results                     │ when collapsed│
└──────────────┴──────────────────────────────────────┴───────────────┘
```

CSS layout classes on `#workspaceShell` / `.paper-search-layout`:

| Class | Effect |
|-------|--------|
| `sidebar-collapsed` | Left rail icons-only |
| `right-sidebar-collapsed` | Right rail icons-only |
| `right-sidebar-hidden` | Right rail fully hidden (all aside sections unchecked) |
| `aside-user-hidden` | Individual right-panel section hidden |
| `collection-user-hidden` | Collections panel or metadata/synthesis/chat block hidden |

## Key frontend modules

| Area | Where | What to review |
|------|-------|----------------|
| Markup / shell | `frontend/index.html` | `#workspaceShell`, studio panels, aside toggles, reset button |
| State + UX logic | `frontend/js/app.js` | `bindSidebarUX`, visibility helpers, `resetAuthorCorpus`, reference picking |
| Layout / motion | `frontend/css/styles.css` | `.workspace-shell`, `.paper-search-layout`, collapse / float rules |

### Important `app.js` functions

| Function | Role |
|----------|------|
| `showWorkspacePanel(id, options?)` | Switch studio panel; optional `scrollTarget` |
| `applyAsideSectionVisibility()` | Sync right-rail section checkboxes → DOM + `right-sidebar-hidden` |
| `applyCollectionSectionVisibility()` | Sync collections panel / block checkboxes |
| `setSidebarCollapsed` / `setRightSidebarCollapsed` | Collapse rails; persist `rp-sidebar-collapsed` / `rp-right-sidebar-collapsed` |
| `syncRightSidebarIconStates()` | Icon strip mirrors which sections are actually visible |
| `addSelectedSearchToReferences` / `addSelectedCorpusToReferences` | Merge into citation set, or navigate to pick papers |
| `resetAuthorCorpus()` | Clear author/corpus/blueprint UI state |

## Milestones

### Phase 6.1 — Unified Research Studio surface

- [x] Merge search, author corpus, and style blueprint into one Research Studio layout
- [x] Floating / stacked right-rail author tools (`author-corpus-float-stack`)

### Phase 6.2 — Sidebar UX

- [x] Left rail collapse to icons (persisted)
- [x] Studio order: Research → Writing → STORM
- [x] Collections embedded above search results
- [x] Show/hide toggles for collection blocks and right-panel sections
- [x] Bulk All / None for checkbox groups

### Phase 6.3 — Right rail + Writing handoff

- [x] Right-rail collapse with visibility-synced icons
- [x] Full hide when all right-panel sections are off
- [x] Writing Studio “Add search/corpus papers” routes to Research Studio when empty
- [x] Author Corpus **Reset** control

### Phase 6.4 — Docs

- [x] README, PHASE_6, DEVELOPER (incl. code review guide), ARCHITECTURE, USER_GUIDE

## Out of scope

- New FastAPI routes or agents (reuse Phase 2–4 APIs on port **8004**)
- Persistence beyond `localStorage` collapse flags and in-memory backend stores
- Changing STORM / writing agent prompts

## Ports

| Worktree | Backend | Frontend |
|----------|---------|----------|
| Phase 4 complete (`storm-complete`) | 8004 | 3004 |
| Phase 6 (`phase-6`) | **8004** (API unchanged) | **3006** recommended |

`frontend/js/app.js` sets `API_BASE_URL = 'http://localhost:8004'`. Serve the Phase 6 UI on **3006** so it can run beside other worktrees while sharing the same backend port, or point `API_BASE_URL` at another backend if needed.

## Review focus (for PR reviewers)

1. **No accidental API drift** — Phase 6 should not change backend contracts.
2. **Panel aliases** — `PANEL_ALIASES` maps legacy targets (`feature-collections`, `feature-author-corpus`, …) into `feature-discovery`.
3. **Visibility vs collapse** — unchecked sections hide content; collapse only shrinks chrome; both can apply together.
4. **Citation vs style pools** — reset/clear paths must not mix style corpus into citation references unless the user adds them.
5. **Empty-selection UX** — Add search/corpus buttons must navigate, not silently no-op.

See [DEVELOPER.md](./DEVELOPER.md#code-review-guide-phase-6) for a full checklist.

## Related docs

- [DEVELOPER.md](./DEVELOPER.md) — setup and code review guide
- [USER_GUIDE.md](./USER_GUIDE.md) — end-user workspace walkthrough
- [ARCHITECTURE.md](./ARCHITECTURE.md) — system + worktree layout
- [PHASE_4_STORM.md](./PHASE_4_STORM.md) — inherited STORM baseline
- [PHASE_3_WRITING_AGENT.md](./PHASE_3_WRITING_AGENT.md) — writing / citation pools
