# Nocturne — Design System (MASTER)

> Generated with **ui-ux-pro-max** skill (v2.15.0) for the Nocturne desktop workspace.
> Provenance: `--design-system` runs returned landing-page patterns that did not fit a
> desktop Qt app (see "Verification" at the bottom), so the *style*, *accessibility*
> and *color* direction below is synthesized from **verified matches** — the style rows
> `Dark Mode (OLED)` + `Minimalism & Swiss Style` (dials: variance 3, motion 3, density 8),
> domain results from `color` (high-contrast dark palettes) and `ux` (focus/keyboard),
> plus the project's fixed periwinkle-accent obsidian brand from the v1.2.0 redesign.
> Unverified auto-persist was deliberately avoided (skill rule: "Do not persist unverified output").

## 1. Product direction

| Dial | Setting | Meaning in Nocturne |
|------|---------|---------------------|
| Mode | **Dark / OLED-first** | Near-black obsidian surfaces, bright text, low light emission, eye-friendly for long writing sessions |
| Style | **Minimalism & Swiss** | Functional, grid-based, essential — no decoration without meaning |
| Variance | **3/10** centred | Symmetric 3-pane workspace, restrained accents |
| Motion | **3/10** subtle | No decorative animation; feedback is instant state change (hover/pressed/focus borders — Qt stylesheets have no CSS transitions) |
| Density | **8/10** dense | Dashboard-like inspector, compact rows, 4/8 px spacing rhythm |

## 2. Color tokens (final Minima neutral shell)

The final v1.2.0 shell is fixed and near-black; one muted periwinkle accent drives focus, pressed states and secondary dialogs.

| Role | Hex | Notes |
|------|-----|-------|
| Canvas / editor / transport | `#090A0B` | OLED deep black |
| Left rail | `#0D0E10` | charcoal, not gray |
| Right inspector / cadence dock | `#0A0B0C` | one step above canvas |
| Cards / inputs | `#111214` | quiet surface |
| Hover / selected row | `#17191B` | no bright fills |
| Hairline border | `#17191B`–`#1A1C1E` | 1 px only |
| Primary text | `#E4E5E7` | body |
| Secondary | `#B9BBBF` | titles, active nav |
| Muted / inactive nav | `#6E7076` | dimmed rest state |
| Gutter microtype | `#7C8088` | readable live syllable counts, one per bar (10 px) |

Rhyme fills: the palette hue is desaturated and light-clamped for the page, then drawn at **0.82 alpha** with **4 px** rounded pill corners cut after the text paint.

**Text tone scale (body/action tones verified ≥4.5:1 on the neutral surfaces):**

| Token | Hex | Contrast |
|-------|-----|----------|
| Primary text | `#E4E5E7` / `#FFFFFF` | ≥ 13:1 |
| Secondary | `#B9BBBF` | ≥ 9:1 |
| Tertiary (disabled-except) | `#B9BBBF` | ≥ 9:1 |
| Muted meta | `#6E7076`, `#77797E` | ≥ 4.5:1 |
| Decorative microtype | `#3D3F44` | intentionally below body floor; captions only |
| Status WIP / Draft / Done | `#D9A441` / `#B9B9C6` / `#8FBF8A` | text + label (never color alone) |

Rules: functional colors always paired with text (`color-not-only`); disabled states are the sole exception to the 4.5:1 floor (`:disabled` tones `#636370`, `#4C4C5A`, `#6B6B7A`).

**Home & Lyrics fixed page palette:**

These tokens drive the shell on `HomePage` and `LyricListPage`; the app ships one palette, so both pages stay pixel-identical across launches.

| Role | Hex | Notes |
|------|-----|-------|
| Page canvas | `#0E0E13` | Home, project list, lyric editor |
| Card / input / button rest | `#16171A` | 10 px cards, 8 px inputs |
| Elevated / hover | `#1B1C21` | quiet one-step lift, never a bright fill |
| Hairline | `#232529` | 1 px only; scrollbar track `#0E0E13` |
| Hover border | `#34363D` | pointer feedback |
| Focus border | `#5B5478` | inputs and row actions |
| Selected border | `#4A4468` | active project row / primary action |
| Accent | `#A8A2CE` | muted periwinkle, section headers and thumbnails |
| Accent hover | `#C9C4E8` | small emphasis only |
| Accent soft | `rgba(168, 162, 206, 0.12)` | stat pills and focus wash |
| Primary text | `#F4F4F7` | body and names |
| Muted text | `#8E939E` | metadata, hints |
| Placeholder | `#676B73` | search fields |

Scrollbars inside Home, the project list and the lyric page use the same `#0E0E13` track and `#232529` handle, so no stray accent leaks into those pages. Rhyme capsules stay functional color: the existing palette hue is desaturated toward the page and painted at **0.82 alpha** with **4 px** rounded corners.

## 3. Typography

- Family: **SF Pro** (local, offline-safe) + **Consolas** for data/monospace (timers, version pills) — `number-tabular` via fixed-pitch digits.
- Scale (px): **8** (cadence caption) · **9** (section headers) · **10** (player timer, gutter, rows) · **11** (player title, UI/inspector, sidebar version stamp) · **12** (explorer label) · **13** (tooltips) · **15** (sidebar navigation, centred lyric title) · **16** (brand, header waveform glyph).
- Lyric canvas: **15 px** SF Pro on a **21.8 px** baseline with **normal (0) tracking**; the header slider scales it from **11–36 pt** and the baseline stays fixed so roughly 24 bars fit without scrolling at 1360×768.
- Floor: body copy stays at **10 px or above**; 8–9 px is reserved for decorative metadata (captions, transport state), never for instructions or primary actions.
- Hierarchy via weight (400/500/600) + spacing, not color noise.
- Uppercase labels at **14 px** or smaller use **0.05em** tracking; body text uses normal tracking. Keep tracking proportional to the rendered type size.
- **Home headline:** one borderless, focusable **24 px / 600** label in `#FFFFFF` with **-0.01em** tracking, reading **"<Phrase>, <Name>."** in sentence case with a final period. The time-of-day phrase and profile name share the same size, weight, color and tracking; no separate kicker type, uppercase transform, letter-spacing or muted color remains. The phrase capitalizes only its first letter, while the name preserves its original case. The headline starts at the page's 28 px inset and takes its intrinsic text width.

## 4. Components (Qt/QSS)

- **Surfaces**: 4–8 px radius, 1 px hairline border, no gradients, no shadows. The lyric track header is frameless and **46 px** with a single bottom hairline; the transport deck is borderless and 58 px with a single top hairline.
- **Startup state**: Home is the initial page, the Track Explorer has no tabs or current row, and the workspace is blank — no starter lyrics or placeholder track is written.
- **Page tops**: Home, Lyrics, Analysis and Tools use a breadcrumb-free top edge. The old `[Home] Dashboard` and `[Lyrics] My Lyrics` eyebrow captions are removed; the active sidebar pill is the sole location cue, and content begins directly at the page's top margin (18 px Home, 16 px project list).
- **Track tabs & neutral close**: opening a track from Home, the Lyrics project list or **+ New Track** adds a tab and activates it; selecting an existing explorer tab switches without duplicating. The explorer is the tab strip and lists only open tabs, in opening order. Rows carry no waveform; a compact **×** appears in the reserved **18×16** slot only while that row is hovered or keyboard-focused. Close from that **×**, **Close Tab** in the row menu, the borderless **✕** at the far right of the lyric header, or **Esc** / **Ctrl+W** outside a text field. Pending edits save before the active tab closes. Closing an inactive tab removes its row and leaves the active sheet untouched; closing the active tab activates the next tab to its right, or the nearest tab to its left. Closing the last tab resets the editor, selection, inspector readouts, search state and audio player to the Home baseline — **No audio file. Load here.** with a flat waveform. No placeholder track is created by closing an empty workspace.
- **Transport**: waveform peaks come from the loaded audio (empty state is a flat baseline). The player title uses the audio filename without its extension; when empty it becomes a clickable **No audio file. Load here.** prompt and a quiet 24 px **×** unloads the loaded file. The repeat icon is muted `#50545C` off and white on, with no ON/OFF pill. Space toggles playback from the current position when the play button or waveform is focused, and text fields keep typing.
- **Lyric header**: one **46 px** row with equal **154 px** side slots, a fixed **216 px** centre slot and equal stretches on both sides, so the title group is mathematically dead-centre. The left slot carries a quiet **Aa** marker, a 2 px **11–36 pt** slider and a live **pt** readout on one vertical centreline; the centre pairs a transparent **16 px** waveform glyph with **9 px** spacing to the **15 px / 500** white title; the right slot holds two **28 px** full-screen/close controls with **7 px** spacing. The close icon is borderless and muted **#7C8089**, brightening to **#FFFFFF** on hover. The section marker has moved out of the single-row header and remains in the lyric canvas.
- **Buttons**: `QPushButton` (base) + `PrimaryBtn`, `OutlineBtn`, `DangerBtn`, `PlayerCtrl`, `RowMenuBtn`, `NavBtn`, `EdgeArrowBtn`, `GearBtn`, `ProfileBtn`, `SectionToggle`, `IconBtn`.
  States: `:hover`, `:pressed`, `:focus`, `:disabled` — every ID-styled button has an explicit `:focus` rule (Qt specificity requires it).
- **Focus ring**: accent-colored 1–2px border + elevated background (`focus-states`); Danger/Primary use `accent_fg` (white) for visible focus.
- **Icons**: monochrome vector discipline — SVG (`build_gear_svg`, `build_dropdown_arrow_svg`) for settings/controls; geometric text glyphs (▶ ◀ ▲ ▼ • • •) only where already established; **no emoji as control icons**.
- **Inputs**: `QLineEdit`/`QSpinBox`/`QComboBox` focus → accent border + elevated fill; labels via visible headings + `setAccessibleName`. On Home and Lyrics the focus pair is fixed: `#1B1C21` fill with a `#5B5478` border.
- **Home headline interaction**: the combined headline is a focusable, borderless `QLabel` subclass, not a button; mouse release inside its rect, Return/Enter or Space cycles to the other phrase in the current local-hour slot while the name and final period stay fixed. It has no menu, no chevron and no extra chrome. Keyboard focus gets a translucent periwinkle wash. The phrase is chosen with `random.choice` at launch, every Home entry, and after a profile rename or switch.
- **Home/Lyrics surfaces**: cards use **#16171A** on **#0E0E13** with **1 px #232529** hairlines and **10 px** radius; inputs and outline actions use **8 px** radius; stat pills are translucent periwinkle capsules; metadata and counts use Consolas/monospace. Hover lifts to **#1B1C21** and **#34363D** without moving layout.
- **Lists/rows**: `LyricRow` / `LyricRowSelected`, status label + color, pills `MetaPill`, elided text with tooltips.
- **Track Explorer**: `TrackExplorerList` hides the vertical scrollbar while preserving wheel scrolling; a 32 px bottom fade appears only while more tabs remain below and clears at the end so the last row stays fully readable. Its heading is 12 px / 700, while **Home / Lyrics / Analysis / Tools** use 15 px labels. The explorer lists only open tabs, in opening order; unopened tracks remain in Home and Lyrics. Rows use a 13 px badge-to-title gap, reserve the former **18×16** icon slot for the close target, and vertically centre the title. No waveform is drawn. The **×** is invisible at rest and appears only on row hover or keyboard focus; row geometry and title measure do not change. Only the active tab's lyrics render in the editor. Full titles are available from a plain-text-safe hover tooltip. **Settings** shares the `NavBtn` style, 30 px height, 14 px glyph, 11 px inset and the same 13 px icon-to-label gap so its padding, type and left edge align with the top navigation.
- **Right inspector**: **Analysis**, **Tools**, **Status** and **Metadata** are four independent collapsible cards. Tools contains only **Import Text**, **Export PDF** and **Clean Up**; Status and Metadata keep persistent headers rather than appearing as Tools actions, collapse when the workspace returns to neutral, and scroll their content into view when expanded. The active Status card shows an **Auto / Manual** source toggle, **WIP / Draft / Done** pills and four 25 px progress rows (Word Count, Lyric Lines, Syllable Count, Rhyme Count); expanded cards taller than the rail align their bottom edge above the cadence dock. With no active workspace the controls and rows are replaced by a transparent 100 px page holding the centred 12 px #6E727A message **No lyrics opened yet, there's nothing to show.**
- **Sidebar version stamp**: a borderless 18 px footer row under Settings pairs a 14 px monochrome crescent with **v1.2.0** at 11 px / 500 in `#6E727A`; an 11 px left inset aligns its icon with the navigation, and 9 px of breathing room above and below centres it between Settings and the player.
- **Tooltips**: the global `QToolTip` card uses **13 px** `#F4F4F5` on `#1B1D20`, a 1 px `#3A3D43` border, **10 px vertical / 12 px horizontal** padding and an **8 px** radius — legible over dense controls without covering them.
- **Spacing**: 4/8 px rhythm (`setSpacing` 4/6/8/10/12 by level), 8px+ between pointer targets; sidebar action and track-row icon gaps use a deliberate **13 px** exception, with 9 px around the version stamp.

## 5. Interaction rules

- Pointer targets ≥ **24×24 px** (WCAG 2.2 AA for pointer input; desktop exceptions are documented for the compact 6-dot rhyme-scheme sprite, which is keyboard-focusable, named and 16px with a white focus ring, and for the 18×16 tab-close slot, which is named and keyboard-focusable).
- Press feedback within one event cycle (`:pressed` bg/border change; no layout shift).
- Hover is never the only affordance (`hover-vs-tap`): clicks drive everything; hover adds emphasis.
- **No stray editor popups**: the lyric canvas does not show a `QToolTip` on pointer movement; rhyme detail remains in the inspector. The `@`/`[` structure list is a parented, focus-less child, dismissed by a click, focus loss, hide, Escape or insertion. Right-click `Add to Custom Slang` / `Set how I pronounce` and drag selection remain intact.
- Cursor `PointingHandCursor` on cards/rows; buttons keep platform behavior.
- **Close Track** uses a 28 px borderless lyric-header control, muted until hover, and closes the active tab; it is disabled when the workspace is already neutral. Each open tab also reveals a compact **18×16** **×** in its right-hand slot on row hover or keyboard focus. Closing the active tab activates the next tab to the right, or the nearest tab to the left; the last close removes every row and returns Home. The full-screen toggle shares the 28 px box, 7 px spacing and vertical centre. **Esc** clears an open lyric search first; **Esc** / **Ctrl+W** are ignored while a text field has focus so normal editing is never interrupted.
- Loading feedback: busy cursor wrapping synchronous PDF export (`loading-buttons`); analysis/live tools use their existing async badges.
- Destructive actions confirm first (`confirmation-dialogs`) and are styled `DangerBtn`.
- Keyboard: every action reachable (Tab cycle verified); collapsible headers get `StrongFocus`; Escape closes dialogs (native modal).

## 6. Verification (skill Pre-Delivery Checklist mapping)

- [x] Body and action text ≥ 4.5:1; decorative gutter/caption microtype is intentionally lower and never the sole carrier of meaning
- [x] Visible focus on every interactive control (QSS rules + runtime focus test)
- [x] Icon-only controls have accessible names (Qt `setAccessibleName` = aria-label)
- [x] No emoji as structural/control icons (control lines scanned clean)
- [x] Primary pointer targets ≥ 24×24; transport icons are 24×24 and the play control is 32×32, all with tooltips and accessible names
- [x] Disabled states clear + exempt from text-contrast floor
- [x] Press feedback without layout shift
- [x] Tab/keyboard traversal without crashes (25-cycle test)
- [x] All three target sizes re-tested (1360×768, 1480×900, 1100×768)
- [x] Numerical data uses mono/tabular figures
- [x] Real-data statistics only (no placeholder content)
- [x] Home headline time-slot matrix (00/04/05/11/12/18/19/23), sentence casing, punctuation, click cycling, keyboard activation and the single white 24 px headline verified
- [x] Home, project list and lyric page screenshots stay pixel-identical under the single fixed palette
- [x] Editor move/press/drag/click/tag-insertion sweeps produce zero top-level tooltip or dialog popups

## 7. Deliberate deviations (documented exceptions)

- **No CSS/GSAP motion**: Qt stylesheets have no transitions; "animate state changes" degrades to the instant, high-contrast state changes above (tone matching `--motion 3` anyway).
- **Mobile-only rules don't apply**: 44pt touch targets, responsive breakpoints (375–1440), dynamic type scaling, safe areas — replaced by desktop equivalents (24×24 pointer targets, splitter layout with clamped widths tested 1100–1480+).
- **Fonts**: Google-Fonts pairings from the skill are web assets; Nocturne ships SF Pro locally (offline product requirement) and follows the scale/hierarchy rules instead.
- **Prose emoji** (e.g. flavor lines in the Pen Meter coach copy) are tonal copy, not icons; they were left. Control/button/tab/header emoji were all removed.
- **Lorem/placeholder chips in `--design-system` banner palettes** were not adopted (they'd erase the established brand); the verified dark-mode methodology + contrast requirements were.

## 8. Out-of-scope observable notes

- Very large track libraries rebuild the lyric list in one pass (fine for typical use; virtualization is a future item if lists exceed ~500 projects).
