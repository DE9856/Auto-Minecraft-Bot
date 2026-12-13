---
name: CraftMind
description: A local command page for an autonomous Minecraft agent, speaking the game's own visual language.
colors:
  forest-ground: "#101712"
  map-ground: "#0c120e"
  forest-panel: "#18231c"
  forest-raised: "#223128"
  forest-raised-2: "#29372d"
  hairline: "#263629"
  hairline-strong: "#34483a"
  hairline-hover: "#46604e"
  text-primary: "#e8f0e7"
  text-secondary: "#a8b5a8"
  text-tertiary: "#8a978a"
  moss: "#79c96f"
  moss-hi: "#90d886"
  moss-ink: "#0b1a0c"
  moss-wash: "rgba(121, 201, 111, .13)"
  emerald: "#43a879"
  emerald-wash: "rgba(67, 168, 121, .14)"
  teal: "#55b8a5"
  teal-wash: "rgba(85, 184, 165, .14)"
  amber: "#d5a653"
  amber-wash: "rgba(213, 166, 83, .14)"
  ember-red: "#d96b63"
  ember-red-text: "#f0a39b"
  red-wash: "rgba(217, 107, 99, .14)"
  sky-blue: "#6ba9d6"
  slot-well: "#142019"
typography:
  display:
    fontFamily: "Geist, ui-sans-serif, system-ui, -apple-system, Segoe UI, sans-serif"
    fontSize: "28px"
    fontWeight: 600
    lineHeight: 1.15
    letterSpacing: "-0.025em"
  mono-readout:
    fontFamily: "Plex Mono, ui-monospace, Cascadia Mono, Menlo, monospace"
    fontSize: "20px"
    fontWeight: 500
    lineHeight: 1
    letterSpacing: "-0.02em"
    fontFeature: "\"tnum\""
  headline:
    fontFamily: "Geist, ui-sans-serif, system-ui, sans-serif"
    fontSize: "16px"
    fontWeight: 600
    lineHeight: 1.4
  title:
    fontFamily: "Geist, ui-sans-serif, system-ui, sans-serif"
    fontSize: "14.5px"
    fontWeight: 600
    lineHeight: 1.4
    letterSpacing: "-0.005em"
  section:
    fontFamily: "Geist, ui-sans-serif, system-ui, sans-serif"
    fontSize: "13px"
    fontWeight: 600
    lineHeight: 1.4
    letterSpacing: "-0.005em"
  body:
    fontFamily: "Geist, ui-sans-serif, system-ui, sans-serif"
    fontSize: "14px"
    fontWeight: 400
    lineHeight: 1.5
    fontFeature: "\"ss01\", \"cv11\""
  body-conversation:
    fontFamily: "Geist, ui-sans-serif, system-ui, sans-serif"
    fontSize: "14.5px"
    fontWeight: 400
    lineHeight: 1.55
  label:
    fontFamily: "Geist, ui-sans-serif, system-ui, sans-serif"
    fontSize: "12px"
    fontWeight: 400
    lineHeight: 1.5
  mono-data:
    fontFamily: "Plex Mono, ui-monospace, Cascadia Mono, Menlo, monospace"
    fontSize: "12.5px"
    fontWeight: 500
    lineHeight: 1.5
    fontFeature: "\"tnum\""
  mono-log:
    fontFamily: "Plex Mono, ui-monospace, Cascadia Mono, Menlo, monospace"
    fontSize: "12px"
    fontWeight: 400
    lineHeight: 1.6
rounded:
  slot: "4px"
  sm: "6px"
  md: "8px"
  composer: "12px"
  pill: "999px"
spacing:
  xs: "4px"
  sm: "6px"
  md: "10px"
  inset-card: "14px"
  inset-panel: "16px"
  thread-gap: "22px"
  gutter: "24px"
components:
  button:
    backgroundColor: "{colors.graphite-raised}"
    textColor: "{colors.warm-white}"
    typography: "{typography.label}"
    rounded: "{rounded.sm}"
    padding: "0 12px"
    height: "32px"
  button-hover:
    backgroundColor: "{colors.graphite-raised-2}"
  button-primary:
    backgroundColor: "{colors.moss}"
    textColor: "{colors.moss-ink}"
    rounded: "{rounded.sm}"
    padding: "0 12px"
    height: "32px"
  button-primary-hover:
    backgroundColor: "{colors.moss-hi}"
  button-ghost:
    backgroundColor: "transparent"
    textColor: "{colors.text-secondary}"
    rounded: "{rounded.sm}"
    padding: "0 12px"
    height: "32px"
  button-danger-hover:
    backgroundColor: "{colors.red-wash}"
    textColor: "{colors.ember-red}"
  send-button:
    backgroundColor: "{colors.moss}"
    textColor: "{colors.moss-ink}"
    size: "36px"
  composer:
    backgroundColor: "{colors.graphite-surface}"
    textColor: "{colors.warm-white}"
    rounded: "{rounded.composer}"
    padding: "10px 10px 10px 16px"
  field-input:
    backgroundColor: "{colors.charcoal-ground}"
    textColor: "{colors.warm-white}"
    typography: "{typography.mono-data}"
    rounded: "{rounded.sm}"
    padding: "0 9px"
    height: "30px"
  status-pill:
    backgroundColor: "{colors.graphite-surface}"
    textColor: "{colors.text-secondary}"
    rounded: "{rounded.pill}"
    padding: "0 10px 0 9px"
    height: "26px"
  state-pill-running:
    backgroundColor: "{colors.moss-wash}"
    textColor: "{colors.moss-hi}"
    rounded: "{rounded.pill}"
    padding: "0 9px"
    height: "24px"
  state-pill-stopped:
    backgroundColor: "{colors.sand-wash}"
    textColor: "{colors.sand}"
    rounded: "{rounded.pill}"
  state-pill-failed:
    backgroundColor: "{colors.red-wash}"
    textColor: "{colors.ember-red-text}"
    rounded: "{rounded.pill}"
  item-chip:
    backgroundColor: "{colors.graphite-raised}"
    textColor: "{colors.warm-white}"
    rounded: "{rounded.sm}"
    padding: "1px 8px 1px 4px"
  run-card:
    backgroundColor: "{colors.graphite-surface}"
    rounded: "{rounded.md}"
    padding: "12px 14px"
  inventory-slot:
    backgroundColor: "{colors.graphite-surface}"
    rounded: "{rounded.slot}"
  inventory-slot-hover:
    backgroundColor: "{colors.graphite-raised-2}"
  tab-selected:
    backgroundColor: "{colors.graphite-raised-2}"
    textColor: "{colors.warm-white}"
    height: "32px"
---

# Design System: CraftMind

## Overview

**Creative North Star: "The Game's Own Ledger"**

CraftMind is a dark operations surface that reads like a conversation sitting beside the game it controls. The ground is a near-black charcoal tinted toward moss; graphite surfaces sit one or two steps above it and are separated by 1px hairlines rather than boxed cards. The only illustration is Minecraft's own 16px textures, drawn pixel-crisp: item sprites on every plan step, chip, history row and inventory slot; real heart and hunger sprites in the vitals; the clock item showing the actual time of day. Everything else is quiet, so the sprites and the two accents carry the meaning.

Density is that of a tool glanced at during long sessions: 12–15px type, 32px controls, 14–16px insets, and one live area (the top-down map) that is drawn on canvas with block and chunk lines, the bot's sand-colored trail, entity dots and placed-block sprites. Motion is short and functional (an ease-out curve, 120–320ms), always tied to a real state change, and fully suppressed under reduced motion.

The system refuses the generic AI-dashboard grid of equal cards and the raw log panel: logs exist, but folded behind a "Technical details" disclosure in mono, below the human-readable checklist.

**Key Characteristics:**
- Moss-tinted charcoal ground; graphite tonal steps; 1px hairlines as the main separator.
- Two accents with fixed jobs: moss for live state and primary action, sand for secondary state, warnings and the trail.
- Minecraft textures, `image-rendering: pixelated`, are the only imagery.
- Geist for interface text; IBM Plex Mono only for numbers, coordinates, timestamps and raw logs.
- State is shown with 12% color washes on pills and rows, not with solid fills.

## Colors

**Forest & Emerald** (2026-12-13, CHANGELOG §47): forest-green grounds instead of grey, with one meaning per accent.

- **Grounds:** Forest Ground (`#101712`) behind everything; the three panes are Forest Panel (`#18231c`) with a 1px Hairline Strong frame and 12px corners, 8px apart; cards, the composer and data cells are Forest Raised (`#223128`); hovers and the user's bubble Raised 2 (`#29372d`). The map's floor is Map Ground (`#0c120e`).
- **Moss** (`#79c96f`): the primary button and send, done/arrived states, the bot itself (map arrow, held-item slot). Text on it is Moss Ink.
- **Emerald** (`#43a879`): work in progress: running task cards (border and 3px glow ring), the running step, spinners, task progress bars; the tinted surface of CraftMind's reply bubbles (8% fill, 20% border).
- **Teal** (`#55b8a5`): planning and navigation: walk cards and their bars, the marching route line, waypoints.
- **Amber** (`#d5a653`): waiting and important places: queued tasks (dashed card border), stopping, home, a walk's target and its breathing ring.
- **Ember red** (`#d96b63`): failure and hostile mobs. **Sky blue** (`#6ba9d6`): players.
- Cancelled is neutral grey (Raised 2 with secondary text), never a colour.
- Terrain and items keep the game's own colours.

### Named Rules
**One Meaning Per Accent.** Emerald is "working", teal is "moving or planning", amber is "waiting or a place that matters", moss is "done, primary, or the bot". Never use an accent for decoration.

**The Wash Not Fill Rule.** State pills use a 13–14% wash of their accent with a light tint of it as text; solid fills are for buttons that act and for map markers.

## Typography

**Display / UI Font:** Geist variable (with ui-sans-serif, system-ui, Segoe UI)
**Label/Mono Font:** IBM Plex Mono 400/500, declared as "Plex Mono" (with ui-monospace, Cascadia Mono, Menlo)

**Character:** Geist, with stylistic sets ss01 and cv11 on, gives a crisp neutral voice at small sizes; Plex Mono with tabular figures marks anything that is a measured value from the game or the agent.

### Hierarchy
- **Display** (600, 28px, 1.15, -0.025em, balanced wrap; 23px on phones): the empty-conversation greeting only.
- **Headline** (600, 16px): map overlay titles ("World offline").
- **Mono readout** (500, 20px health and hunger values with a 12px Text Tertiary "/20"; 17px for X, Y and Z): the numbers glanced at most, set bigger than their labels.
- **Title** (600, 14.5px, -0.005em): the run card's task name; the brand word at 15px/600 in the nav.
- **Section** (600, 13px): panel heads (Surroundings, Session) and HUD section heads (Vitals, Activity, Inventory), sentence case.
- **Body** (400, 14px, 1.5): the page default. Agent replies use 14.5px/1.55; user bubbles 15px/1.45; the composer 15.5px. Prose blocks cap at 54ch.
- **Label** (400, 12–12.5px): field labels, asides, meta lines, legend, history meta; color is Text Tertiary. Never uppercase, never tracked out.
- **Mono data** (500, 12.5px, tabular): HP/hunger values, XYZ, seed, item fields in the confirm card, durations in pills (11.5px), timestamps (11.5px), map tags (11px).
- **Mono log** (400, 12px, 1.6): the raw agent output inside "Technical details".

### Named Rules
**The Mono Is Data Rule.** Plex Mono appears only on values the backend produced: numbers, coordinates, item ids, timestamps, keyboard keys and logs. Headings, labels and sentences are always Geist.

## Layout

**The map is the centre of the app.** Desktop (1280px and up) is a fixed-height app below a 52px nav: three panes in a grid of `clamp(340px, 25vw, 460px) | minmax(0, 1fr) | clamp(286px, 19vw, 340px)` (conversation, map, bot; about 25 / 57 / 18% at 1920px), separated by 1px hairlines. The nav is a three-part grid (brand and status pill / session facts / seed controls and the world button); the seed controls fade out while a world is live.

- **Conversation (left):** a 44px head ("Conversation" and a Tasks button that summarises "1 running · 2 queued"), a task drawer that opens under the head (Now, Queued with a remove button per job, Finished; rows jump to their card), the thread (16px gutters, 20px between messages) and the composer pinned at the bottom. With no messages the thread shows the compact start: the tech ladder, the greeting, three steps, and "Try one" with five example commands (items and walks), each showing what the parser reads it as.
- **Map (centre):** the canvas fills the pane. Floating on it, on 90% ground panels with a soft lift: the title (World, live tag, seed) top left; Near / Area / Wide (16, 48, 160 blocks), Follow the bot, and Layers top right; the hover readout (x, z, y and the top block) bottom left; zoom bottom right; a walk's status bar and toasts bottom centre; the block action panel next to the picked block. Offline, a centred panel with the map sprite, the seed controls and Start world covers it.
- **Bot (right):** a 44px head, then World and Bot connection cells, vitals, Now, Position, Inventory (in hand + a 6-column grid that only shows the rows it needs) and Seen nearby, scrolling on its own.

From 900px to 1279px the bot pane becomes a 320px panel that slides in from the right (the nav's Bot button, Escape closes it) and a small health and hunger chip stays on the map. Below 900px a 44px tab bar (Chat, Map, Bot; Map first) switches one full-height pane at a time.

Spacing rhythm: 4/6/10px gaps inside controls, 12px card insets, 16px panel insets, 12px from the map's edge to its floating panels.

## Elevation & Depth

Flat and tonal. Depth comes from stepping the graphite ramp (map ground below page, page below surface, surface below raised) and from 1px hairlines; panes and sections never float.

### Shadow Vocabulary
- **Composer lift** (`box-shadow: 0 10px 30px -12px rgba(0,0,0,.7), 0 1px 0 rgba(255,255,255,.03) inset`): the composer only, the single element that sits above the thread. On focus it adds a `0 0 0 3px` moss ring at 12% and a moss border at 55%.
- **Tooltip** (`box-shadow: 0 6px 16px -6px rgba(0,0,0,.8)`): inventory slot tooltips.
- **Status halo** (`box-shadow: 0 0 0 3px rgba(108,192,112,.18)`): the moss dot in the online/running status pill.
- **Slot count shadow** (`text-shadow: 1px 1px 0 #2a2a2a`): the stack count on inventory slots, reproducing how Minecraft itself draws item counts. It belongs to the inventory slot and nowhere else.

- **Map panels** (the same lift as the composer, on `rgba(14,16,15,.9)` with a 6px backdrop blur so the terrain stays readable under them): everything that floats on the map.

### Named Rules
**The Hairline Rule.** Regions are separated by a 1px line in Hairline, not by cards, gaps or shadows. Only the composer, the panels floating on the map and transient tooltips cast a shadow.

## Shapes

Gently rounded, small radii: 6px on controls and chips, 8px on cards, 4px on inventory slots and skeletons, 12px on the composer, full pills for status and state. The user's message bubble uses an asymmetric 14px/14px/4px/14px corner that points toward its sender. Icons are 16px stroked SVG line icons (1.6 stroke, round caps and joins) inheriting text color; game imagery is never redrawn as vectors. All Minecraft textures render with `image-rendering: pixelated` so their pixels stay square at any scale.

### Named Rules
**The Native Pixel Rule.** Game objects are shown with the game's own texture, never an icon, emoji or illustration, and always pixelated. Interface actions (send, stop, play, pin, chevrons) use line icons; game things (items, hearts, hunger, clock, map) use sprites.

## Components

### Buttons
Compact and solid, with a short press.
- **Shape:** gently rounded (6px), 32px tall, 12px side padding, 13px/500 label, optional 16px line icon with a 7px gap. Small variant 28px / 12.5px.
- **Default:** Graphite Raised fill, Hairline Strong border, Warm White text; hover steps to Raised 2 with the hover hairline.
- **Primary:** Moss fill and border, Moss Ink text at 600; hover goes to Moss High.
- **Ghost:** transparent, Text Secondary; hover takes the Raised fill and Warm White text.
- **Danger:** default button with Ember Red text; hover adds the red wash and a 35% red border.
- **Press / disabled:** `scale(.97)` on active; disabled at 40% opacity. Transitions run 180ms on the ease-out curve.
- **Send:** a 36px square moss button (9px radius) at the composer's right edge, arrow icon at 18px; disabled turns Raised 2 with Text Tertiary.

### Chips
- **Item chip:** inline in agent replies; 6px radius, Raised fill, Hairline Strong border, a 16px sprite then the item name at 500.
- **Suggestion chip:** 28px, 7px radius, transparent with a Hairline border and Text Secondary label led by a 16px sprite; hover takes the Raised fill.
- **Status pill (nav):** 26px full pill on Graphite Surface with a 7px state dot; online and running dots are moss with a soft halo, connecting is a sand spinner ring, stopped is sand, error is red. Running adds a moss wash and a 30% moss border.
- **State pill (run card):** 24px full pill, 12px/500 label plus mono duration; running/done in moss wash, stopped in sand wash, failed in red wash.

### Cards / Containers
- **Corner Style:** 8px.
- **Background:** Graphite Surface with a Hairline Strong border; inner dividers in Hairline.
- **Shadow Strategy:** none (see Elevation).
- **Internal Padding:** 12px × 14px heads and footers; 6px × 14px checklist rows.
- **Confirm card:** a 76px left art well (Raised) holding the item's sprite at 40px, then mono fields (count, item, budget, mode) and a primary Go action. Once confirmed it dims to 55% and stops taking input.
- **Run card:** head with a 36px sprite well, task title, meta line and state pill; a checklist of steps in a `22px | 20px | 1fr | auto` grid (status icon, item sprite, label, mono note). Pending steps show an empty ring in Text Tertiary, the running step a moss spinner and a moss-wash gradient, done steps a moss check, failed steps a red x with a struck-through label. Agent events (rests, retries) sit between steps in 12.5px Text Tertiary with a sand icon; replans get a sand divider line. A result row closes the card; raw output is folded below in "Technical details".

### Inputs / Fields
- **Style:** 30–32px tall, 6px radius, Hairline Strong border; values in Plex Mono 12.5–13px. Inside the confirm card inputs use the Charcoal Ground fill so they read as recessed; nav selects use Graphite Raised with a stroked chevron.
- **Focus:** border turns Moss; elsewhere a global 2px moss outline at 2px offset.
- **Disabled:** 45% opacity.
- **Switch:** 28×16px pill track in Hairline Strong; checked turns Sand with a white knob.
- **Composer:** 12px-radius Graphite Surface field with the composer lift, a borderless auto-growing textarea (max 160px) with a moss caret, the send button and a row of suggestion chips underneath.

### Navigation
- **Top nav:** 56px on the ground with a bottom hairline; brand mark (an isometric grass block in moss, dark moss and dirt brown) plus the 15px/600 wordmark and the status pill; centred session facts in 12.5px Text Tertiary with values in Text Secondary; controls right.
- **Mobile tabs:** 45px bar of three equal 32px tabs, 7px radius; selected takes Raised 2 and Warm White, others Text Tertiary.

### Live Map (signature)
A canvas showing the world's real terrain: the server's saved region files are read by `ui/terrain.py`, and each column's top block is coloured with Minecraft's own map palette and shaded the way the in-game map shades it (brighter where higher than the block to the north, darker where lower; water by depth with a checker). A 16% ground wash sits it into the dark UI; unexplored chunks stay Map Ground. Chunk lines in dark ink with x and z labels on the edges, block lines only when zoomed in close (18px a block). On top: the bot's sand trail, the nearest seen ore and log of each kind as their textures, known tables and furnaces (off-screen ones pinned to the edge with a distance), dropped items as sprites, mobs as dots with a red halo and name on hostiles, home and waypoints as line-icon pins (home in warm white, waypoints in sand), a walk's target as a moss flag with a breathing ring and a straight dashed line from the bot (labelled as straight, not the route), and the bot as a moss dot with a warm white ring and a heading wedge worked out from its movement. A radial vignette, then labels on dark tags and a scale bar that picks 4–128 blocks.

Interaction: drag to pan (stops following the bot), wheel or +/− to zoom around the cursor, arrow keys pan, Escape clears. The camera glides with a frame-rate-independent exponential ease (140ms time constant). Clicking a block opens the action panel (sprite, name, x y z, distance; Navigate here / Queue a walk here, Save as waypoint with an inline name field, Set as home, Delete waypoint); it grows from the side nearest the block.

### HUD Vitals and Inventory (signature)
- **Now:** a state pill and the time on the current step, the step in 15px/500, the task as an item chip, and a 4px moss meter of steps done out of the plan (the same count the run card shows, with a 2px moss bar under its head).
- **Position:** X, Y and Z as three mono readouts in hairline-divided cells, then biome, time and dimension as key-value rows with 500-weight values.
- **In hand:** a 44px well with the held item's sprite (moss outline) and its name, above the inventory.
- **Vitals:** label and a 20px mono value on one line, then a row of ten 20px heart or hunger sprites (full, half, empty textures); a changed value pops the sprite (`scale 1.25`, 400ms); low values give a slight periodic shake; no bot dims the row to 25%.
- **Key-value rows:** `18px | 1fr | auto` grid with a line icon (or the clock sprite), a Text Tertiary key and a right-aligned Warm White value, hairline between rows.
- **Inventory slot:** the grid shows as many 9-slot rows as the items need (at least one). Empty slots are transparent with a faint hairline; filled ones are square cells, 4px radius, Graphite Surface with a Hairline Strong border; a slot whose count changed flashes a moss border once (700ms); sprite at 70% (max 32px), mono count bottom-right with the slot count shadow. Hover lifts 1px into Raised 2; the held item gets a 70% moss border and inset ring; a tooltip names the item with its id in sand mono.

## Do's and Don'ts

### Do:
- **Do** separate regions with a 1px Hairline (`hairline`) and step the graphite ramp for depth; keep cards to the conversation (confirm, run).
- **Do** show every game object with its own Minecraft texture, pixelated, at 16px in lists and chips, 18px in vitals, 24–40px in art wells.
- **Do** use moss only for the primary action, live/done state and the bot; use sand for in-between states, warnings and the trail.
- **Do** show state as a 12% wash with accent text (`moss-wash` + `moss-hi`, `sand-wash` + `sand`, `red-wash` + `ember-red-text`).
- **Do** set numbers, coordinates, item ids, timestamps and logs in Plex Mono with tabular figures, and everything else in Geist.
- **Do** keep motion on the ease-out curve (`cubic-bezier(.16, 1, .3, 1)`) between 120ms and 320ms, tie it to a real state change, and honor reduced motion.
- **Do** put text on moss fills in Moss Ink (`moss-ink`).

### Don't:
- **Don't** build the generic AI-dashboard grid of equal cards, or lead with a raw log panel; logs stay folded in "Technical details".
- **Don't** draw game things as line icons, emoji or illustrations; line icons are for interface actions only.
- **Don't** smooth textures: never render a sprite without `image-rendering: pixelated`.
- **Don't** use sand or red as a primary action fill, or put more than one moss-filled button in a region.
- **Don't** add shadows to panes, sections or cards; only the composer and tooltips lift.
- **Don't** set labels or section heads in uppercase or wide tracking.
- **Don't** use the 1px-offset text shadow outside the inventory slot count.
