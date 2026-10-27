# Frontend conventions
- One folder per page under `src/app/(dashboard)/`. Shared pieces go in `src/components/`.
- Every chart has a title, axis labels, units and a one-line metric explanation.
- Show a DataLabelBadge wherever data origin matters, and a FreshnessIndicator for sources.
- Handle loading, empty, success, warning, stale and error states on every data view.
- No hardcoded dashboard numbers. Everything comes from the API.
- Keyboard operable, semantic headings, accessible labels, readable contrast, responsive.
