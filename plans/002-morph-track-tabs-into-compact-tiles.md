# 002 — Morph track tabs into compact tiles

- **Status**: DONE
- **Commit**: unavailable; this workspace is not a Git repository
- **Severity**: MEDIUM
- **Category**: Physicality & origin; Missed opportunities
- **Estimated scope**: 1 file, approximately 50 lines

## Implemented result

- Each track row has a non-interactive `VaultRowSurface` behind its contents.
  The selected fill animates from the expanded row to a centered 38×38px tile
  with an 8px radius, using the sidebar's eased progress.
- Hover fill follows the same shape transition.
- Surface updates do not alter the row layout, text, tooltip, or click behavior.
- `py_compile` passed. An offscreen Qt check rendered the compact tile at
  38×38px, preserved the expanded selected fill, and confirmed the selected
  background does not leak beyond the compact square. The full interactive
  feel check remains to be done in the app.

## Problem

At planning time, the sidebar track tabs were long `QListWidget` rows.
Compact mode hid their title and close button and changed the row style only
after the sidebar-width animation finished; the visible track tile therefore
snapped instead of following the rail transition.

Original compact-state switch:

```python
layout.setContentsMargins(5, 0, 10, 0)
for spacer, expanded_width in getattr(row, "_vault_row_spacers", ()):
    spacer.changeSize(
        0 if compact else expanded_width,
        0,
        QSizePolicy.Fixed,
        QSizePolicy.Minimum,
    )

title = row._vault_title_label
thumb = row._vault_thumb
close_button = row._vault_close_button
title.setVisible(not compact)
close_button.setVisible(not compact)
if compact:
    close_button.set_revealed(False)
if update_tooltip:
    thumb.setToolTip(row._vault_title_tooltip if compact else "")

layout.setAlignment(thumb, Qt.AlignLeft | Qt.AlignVCenter)
row.setStyleSheet(
    "background: #23252C; border-radius: 8px;"
    if compact and active else "background: transparent;"
)
layout.invalidate()
row.updateGeometry()
```

The row is initialized as a 40px-high item with a 26px thumbnail at
Original row initialization:

```python
item.setSizeHint(QSize(0, 40))
...
row_lay.setContentsMargins(8, 0, 10, 0)
...
thumb.setFixedSize(26, 26)
```

## Original target at planning time

- Morph the visual surface of each left-sidebar track/lyric tab from its
  expanded row rectangle to a centered **38×38px square** with an **8px
  corner radius**, synchronized with the 260ms sidebar transition.
- Keep the `QListWidgetItem` height at 40px and keep the thumbnail at 26×26px;
  center the thumbnail inside the compact tile.
- Drive the morph with the same normalized transition progress and
  `cubic-bezier(0.77, 0, 0.175, 1)` curve specified in plan 001.
- Use a non-interactive child paint surface on each `row_w`. Keep it out of
  `_vault_row_layout` so changing its painted rectangle does not resize or
  reflow the row's labels and close button on every frame.
- In compact state, center the square on the 58px rail axis (10px inset on
  either side) and center it vertically in the 40px item (1px top/bottom
  inset). Map the rail center into row coordinates; do not rely on guessed
  parent offsets.
- Preserve the selected-row fill `#23252C`, transparent inactive-row fill,
  title/close visibility, tooltips, and click-to-select behavior.
- On expansion or reversal, start each surface from its current painted
  rectangle and retarget it; never snap back to the expanded rectangle before
  animating.

## Repo conventions to follow

- Track tabs are created by `_add_vault_row_widget`.
- Compact row state is centralized in `_set_vault_row_compact`.
- The existing sidebar transition is centralized in
  `set_left_sidebar_visible`; reuse its progress rather than starting an
  independent timer per row.
- Use PySide6 `QPainter` with antialiasing and the existing dark palette.
  Do not add a dependency or apply `QGraphicsOpacityEffect` to every row.

## Original proposed steps

1. Add a small non-interactive `VaultRowSurface` child to each track row in
   `_add_vault_row_widget`. Store it on the row alongside `_vault_thumb`.
   Keep it outside the row's `QHBoxLayout`.
2. Move compact/selected row background painting from the row stylesheet to
   the surface. In `paintEvent`, draw the active fill with antialiasing and
   an 8px radius inside the surface's interpolated rectangle.
3. Extend the single left-sidebar transition callback to pass normalized
   progress to every current row surface. Interpolate from each surface's
   current expanded/compact rectangle; use the current 58px rail center and
   the row's 40px height for the compact target.
4. Keep row title and close-button state changes in the existing final-state
   path. Ensure the outer clipping viewport hides text naturally during the
   width transition and that compact tooltips are still applied at completion.
5. On expansion and mid-flight reversal, use the same animation progress in
   reverse. Do not add per-row `QTimer`, opacity effect, or a second animation
   clock.

## Boundaries

- Only morph track tabs in the left `vault_list`; do not change Home-page
  `HomeTrackCard` components or the right sidebar.
- Do not change the track-row click, close, selection, tooltip, or item-height
  behavior.
- Do not add dependencies or move the fixed-width inner panel.
- Keep the row layout stable during the morph; only the paint surface changes
  geometry.

## Verification

- **Mechanical**: Run
  `.\.venv\Scripts\python.exe -m py_compile .\main.py`.
- **Offscreen**: With one selected and one unselected track, sample the
  surface rectangle through collapse, expansion, and reversal. The compact
  surface must finish at 38×38px, centered on the rail, and the item remains
  40px high.
- **Feel check**: Collapse and reopen the rail while the selected track row is
  visible. Confirm the long row becomes a centered square without a late
  snap, the thumbnail remains centered, and no title/close text is stranded
  over the tile.
- **Interaction**: Click the compact tile, close a tab in expanded mode, and
  verify selection and tooltips still behave as before.
- **Done when**: Every visible track tab morphs in sync with the rail, reverses
  from its current shape, and preserves existing row interactions.
