# Standalone HTML theme control

## Objective

Give readers of saved standalone HTML reports a readable theme that follows
their system or browser preference by default, with an accessible in-report
choice to override it for the open document.

Success means both production HTML output paths provide the System, Light and
Dark choices; System tracks the current environment, including when it reports
no preference, and printing remains light.

## Scope

Implement the proposed [HTML dark mode spec](../../docs/specs/html-dark-mode.md)
for `review run --format html` and `review render --format html`. The
interactive web application and CLI theme options are outside scope. Keep the
report standalone with embedded styling and no external assets. Keep the
existing report content, navigation, filtering and escaping behaviour.

## Work

1. Inspect the shared standalone renderer and its tests. Confirm that both CLI
   paths use this renderer and identify the Pygments rules that need theme-aware
   foreground and background colors.
2. Add standalone-scoped theme styles for System, Light and Dark. System follows
   the environment through browser color-scheme support; if no preference is
   reported, retain the browser's base appearance. Cover report surfaces,
   links, focus outlines, severity badges, inline code and highlighted or plain
   source blocks. Keep print output light. The existing `_STYLE` and Pygments
   CSS are also embedded by `render_html_fragments`; avoid changing the
   experimental web fragment appearance while implementing standalone themes.
3. Add a visible, accessible theme control to the standalone report and an
   embedded behavior that applies Light or Dark to the open document, resumes
   System tracking when selected and reports the active choice accessibly. Do
   not persist a manual choice across documents.
4. Add focused renderer tests and exercise generated HTML in a browser for
   system preference changes, manual overrides and print styling. Run the
   production suite and record evidence against every acceptance ID.

## Acceptance coverage

Owning spec: [HTML dark mode](../../docs/specs/html-dark-mode.md).

| Acceptance ID | Stage | Verification to collect |
| --- | --- | --- |
| HTML-001 | 2, 4 | Generated CSS follows light and dark system preferences; browser check shows each matching appearance in System mode. |
| HTML-002 | 2, 4 | No-preference or unsupported preference uses the browser's base appearance in System mode; check the generated default and browser result. |
| HTML-003 | 3, 4 | Renderer test finds the visible System, Light and Dark control and accessible active state; keyboard-use browser check. |
| HTML-004 | 3, 4 | Browser check shows Light and Dark apply immediately and remain selected when the system preference changes. |
| HTML-005 | 2, 3, 4 | Browser check shows System follows environment changes and returns from manual override; no-preference retains browser base appearance. |
| HTML-006 | 2, 4 | Review all listed dark surfaces in browser; check foreground/background contrast and badge distinction. |
| HTML-007 | 2, 4 | Renderer test confirms light print rules; browser print preview remains light after Light or Dark is selected. |

## Stages

- [x] Confirm the standalone renderer boundary and theme-related CSS. Check both
  CLI call paths and existing HTML tests; expected result is one shared
  implementation point with no web-app changes. Evidence: `cli._run` and
  `cli._render_command` both reach `cli._render`, which calls `render_html`
  for HTML. The renderer is in `src/exp_codex_app_server/html_report.py`.
  Its `_STYLE` and `_PYGMENTS_STYLE` are also embedded by
  `render_html_fragments`, used by `hacks/interactive_review_fastapi.py`; theme
  CSS and controls therefore need standalone scoping. Existing canonical
  coverage in `tests/test_review_reports.py` checks standalone escaping,
  navigation, snippets, filtering and outcomes. `tests/test_review_cli.py`
  checks invalid HTML render input but has no successful CLI HTML path test.
  No tests were run in this inspection stage.
- [x] Implement theme styles and test the generated output for system light,
  system dark and no-preference cases, including syntax-highlighted and plain
  source, badges and print rules. Evidence: standalone output has a light base
  `color-scheme` and screen-only dark preference rules, including a Monokai
  Pygments palette; the new renderer test checks scoped code and severity
  styles and confirms `render_html_fragments` receives no standalone theme
  rules. `uv run --locked pytest tests/test_review_reports.py` passed (9 tests).
- [x] Implement the accessible in-report selector and embedded behavior.
  Evidence: the report includes a labelled native radio group for System,
  Light and Dark, with System initially checked. Its inline change handler
  updates the open document's `data-theme`; it does not access persistent
  storage. Renderer tests check the choices, initial state, handler and scoped
  manual/system CSS. Browser checks for keyboard operation, active-state
  announcement, immediate override and return to System remain in stage 4.
- [ ] Verify standalone reports in a browser and run
  `uv run --locked pytest tests/`. Record outcomes and gaps for HTML-001 through
  HTML-007, then close this plan using `plans/README.md`.

## Evidence

Stages 1 through 3 are implemented. `src/exp_codex_app_server/html_report.py`
adds standalone-scoped system and manual theme styles, the accessible selector
and the in-document change handler. `tests/test_review_reports.py` checks
fallback and dark CSS, fragment isolation, selector choices, initial state and
non-persistence. `uv run --locked pytest tests/test_review_reports.py` passed
(10 tests). Browser appearance and interaction remain unverified. Record stage
4's browser scenarios, suite result and any unverified acceptance IDs here.

## Next action

Proceed to stage 4 by checking the actual standalone report in a browser and
running the production suite. The spec remains Proposed. System mode uses the
browser's base appearance when no supported color preference is reported.
