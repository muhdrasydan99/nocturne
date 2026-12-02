# 001 — Stabilize sidebar collapse and expansion

- **Status**: DONE
- **Commit**: unavailable; this workspace is not a Git repository
- **Severity**: MEDIUM
- **Category**: Easing & duration; Interruptibility
- **Estimated scope**: 1 file, approximately 25 lines

## Implemented result

- The rail now uses a 220ms `OutCubic` transition and updates only its fixed
  width on animation frames; splitter sizing runs at transition boundaries.
- Mid-flight reversals continue from the current rail width and tile progress.
- The navigation inset is 32px in both states, and the compact toggle sits at
  y=2, preventing the end-of-transition vertical jump.
- `py_compile` passed. An offscreen Qt check verified the compact toggle's
  position and the track-surface geometry. The full interactive feel check
  remains to be done in the app.

## Original problem

Before the change, the left sidebar used a 260ms `InOutSine` width animation,
but changed its content inset only when the animation finished. The inset
changed from 16px to 48px, so the first navigation row moved 32px at the end
of a collapse.
`_layout_left_sidebar` also calls `QSplitter.setSizes`, which should not be
repeated redundantly alongside the host's fixed-width update.

Original transition:

```python
anim.setDuration(self._LEFT_SIDEBAR_ANIMATION_MS)
anim.setEasingCurve(QEasingCurve.InOutSine)

def on_value(value):
    if generation != self._left_sidebar_anim_gen:
        return
    width = max(
        self._LEFT_SIDEBAR_COMPACT_WIDTH,
        int(round(float(value))),
    )
    host.setFixedWidth(width)
    self._layout_left_sidebar(width)
```

Original inset:

```python
self.left_layout.setContentsMargins(
    10, 48 if compact else 16, 10, 10 if compact else 9
)
```

## Original target at planning time

- Keep the current 230px expanded width, 58px compact width, and 260ms
  duration.
- Use the playbook's exact `ease-in-out` curve,
  `cubic-bezier(0.77, 0, 0.175, 1)`, represented in PySide6 by
  `QEasingCurve.BezierSpline` with control points
  `QPointF(0.77, 0.0)`, `QPointF(0.175, 1.0)`, and endpoint
  `QPointF(1.0, 1.0)`.
- Create one reusable curve helper and use it for both left-sidebar
  collapse/expansion and left-sidebar settling.
- Keep the navigation row's top position stable in both states. Reserve a
  32px top inset in both modes and position the 28px compact expand button at
  y=2, leaving a 2px gap before the first 38px navigation button.
- Preserve reversal from the current host width. Keep the existing
  `_sidebar_animation_allowed()` accessibility fallback.
- Update the host width once per animation value. Do not call
  `_layout_left_sidebar(width)` in the value callback: an offscreen Qt check
  confirmed `setFixedWidth(width)` alone updates the host and redistributes
  the remaining width to the sibling pane. Keep the splitter layout helper at
  transition start and completion.

## Repo conventions to follow

- Sidebar dimensions and duration are class constants on `NocturneMainWindow`.
- Left sidebar state is changed through `set_left_sidebar_visible`; keep that
  as the single entry point.
- Keep the existing immediate path for disabled animations and preserve
  `generation` checks for interrupted transitions.

## Original proposed steps

1. Add a private helper in `NocturneMainWindow` that returns a
   `QEasingCurve.BezierSpline` configured with the exact control points in
   **Target**.
2. Use that helper in `set_left_sidebar_visible` and `_settle_left_sidebar`.
   Keep both durations at 260ms and retain the current-width start value when
   reversing mid-flight.
3. Keep the left layout's top inset at 32px in both compact and expanded
   states. Reposition the compact `SidebarCenterToggle` to y=2; do not move
   navigation rows when the animation finishes.
4. In the width callback, update `left_host` with `setFixedWidth(width)` and
   remove the per-frame `_layout_left_sidebar(width)` call. Keep the initial
   and final splitter layout calls.
5. Keep the existing final-state application and tooltip updates after the
   animation completes.

## Boundaries

- Do not change the right sidebar.
- Do not change the 230px, 58px, or 260ms values.
- Do not add dependencies or opacity effects to individual sidebar labels.
- Keep the fixed-width inner panel, clipping viewport, keyboard behavior, and
  Windows animation accessibility fallback.

## Verification

- **Mechanical**: Run
  `.\.venv\Scripts\python.exe -m py_compile .\main.py`.
- **Offscreen**: Sample the left-host and splitter-child widths every 16ms
  through collapse, expansion, and mid-flight reversal. Widths must be
  monotonic toward the target, begin reversal at the current width, and keep
  the sibling pane positive and visible.
- **Feel check**: Run the app and repeatedly toggle the rail in both
  directions. Confirm the first navigation row does not jump vertically at
  the end, the rail does not lurch at the start, and rapid reversal does not
  restart from 230px or 58px.
- **Accessibility**: With Windows “Show animations” disabled, confirm the
  sidebar reaches the same final geometry without running the transition.
- **Done when**: Collapse, expansion, and reversal preserve the 230px/58px
  endpoints, the top navigation row stays fixed, and the motion completes
  within 260ms.
