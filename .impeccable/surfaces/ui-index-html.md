---
version: 1
slug: "ui-index-html"
primary_target: "ui/index.html"
related_targets: []
---

# Command UI (ui/index.html)

Mode: Operate. Code-led (operate surfaces are code-led).
seed: none (waived: the direction is pinned by the user's brief, which names the palette ("deep charcoal", "Minecraft-inspired natural green", "warm sand / muted gold"), the fonts (Geist, IBM Plex Mono), the three-area layout and the components; concept-seed was not run)

Audience/job: start a world, give the bot a plain-language command, confirm the task, then watch it work at a glance.
Constraints: real data only (agent stdout via SSE, /observe every 3 s, world state); one task at a time; the confirm step stays; no bot/src changes until the experiment queue ends (3D view comes later as a second world tab).

## Direction contract

THESIS: a conversation with an agent whose work you can see in the game's own visual language; refuses the generic AI-dashboard grid of equal cards and the raw log panel.
OWN-WORLD: near-black charcoal ground tinted toward moss; graphite surfaces separated by 1px hairlines, not boxes; moss green (state, primary action), sand gold (secondary, warnings, the bot's trail); warm white text. Geist for UI, IBM Plex Mono only for coordinates, counts and raw logs. Minecraft's own 16px textures, rendered pixel-crisp, are the only illustration.
STORY: you type a command, CraftMind answers with the task it read (with the item's real sprite), you press Go, and the plan unfolds as a checklist of real steps.
FIRST VIEWPORT: nav with world state and controls; the conversation with composer at bottom (left, widest); the live area map (centre column) over the session history; the HUD panel (right) with real heart and hunger rows, the game clock, position, and a 9-column inventory grid.
SIGNATURE: the HUD speaks Minecraft: real heart/hunger sprites, the clock item showing the actual time of day, item sprites on every plan step and inventory slot; and a live top-down map with chunk lines, the bot's trail, mobs, drops, and placed tables/furnaces.
RISK: textures must stay crisp at 2x, and the map must look intentional when nothing is nearby.
