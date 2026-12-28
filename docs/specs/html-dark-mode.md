# Standalone HTML appearance

**Status: Accepted.** The developer approved this standalone report appearance
contract. It covers the reports produced by
`review run --format html` and `review render --format html`. Their appearance
should follow the viewing environment's color preference automatically by
default. When the environment does not express a preference, the report stays
in System mode and uses the browser's default appearance. A visible,
report-local theme control lets the reader choose System, Light or Dark; this
is not a CLI option. A Light or Dark choice applies to the open document only;
the report does not save that choice for later documents. Choosing System
resumes tracking the viewing environment. The interactive web application is
outside this spec's scope.

The standalone report layout uses the available viewport width up to a
generous maximum. Navigation stays compact while the review content receives
the remaining width. Narrow viewports stack navigation above the review.
Layout responds to available width, rather than requiring a particular screen
aspect ratio.

| ID | Situation | Observable behaviour |
| --- | --- | --- |
| HTML-001 | A standalone report is opened in System mode with a light or dark viewing-environment preference. | The report uses the matching light or dark appearance. |
| HTML-002 | A standalone report is opened in System mode and the environment does not express a supported preference. | The report stays in System mode and uses the browser's default appearance. |
| HTML-003 | A standalone report is open. | A theme control offers System, Light and Dark choices, and identifies the active choice accessibly. |
| HTML-004 | The reader chooses Light or Dark in the theme control. | The report changes to that appearance immediately and keeps the choice for the open document, even if the environment preference changes. |
| HTML-005 | The reader chooses System, or the report is opened in System mode and the environment preference changes. | The report follows the current environment preference immediately; if none is expressed, it uses the browser's default appearance. |
| HTML-006 | A standalone report uses dark appearance. | The page, navigation, report cards, text, links, inline code, source blocks and syntax-highlighted source use a coordinated dark appearance with readable foreground/background contrast. Severity badges remain distinguishable and their labels readable. |
| HTML-007 | A standalone report is printed. | The report uses a light, paper-readable appearance regardless of the selected screen theme. |
| HTML-008 | A standalone report is opened on a wide or narrow viewport, including 16:9, 16:10 or 3:2 screens. | The report uses available width up to a generous maximum, gives most horizontal space to review content, and stacks navigation above content when columns no longer fit. |
| HTML-009 | A standalone report displays captured source context with recorded bounds. | Show one line number per displayed source line, starting at the context's `first_line` (for example, context lines 7–18 display 7 as the first number even when the finding cites lines 10–15). Keep line numbers out of user-selected and copied source text. |
| HTML-010 | A standalone report displays source context around a finding's cited line range. | Give line numbers inside the cited range more visual prominence than surrounding context numbers in both Light and Dark themes. |
