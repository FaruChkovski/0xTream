# Janitor movement animation — Walk + Idle (2D frame atlas)

Goal: give the live 2D janitor real movement frames while keeping the approved rework look
(olive cap, radio headset, yellow/navy jumpsuit, grey mop with violet clean-wash, bucket tote).

## Deliverable
- New asset `sprites/janitor_anim.png`: 8×2 atlas, 3936×1280 RGBA, every cell 492×640 
  (same cell size as `sprites/janitor.png`).
  - Row 0 — **Walk**, frames 0–7, 8 frames @ 12 fps (0.667 s loop): alternating foot lift with
    inward knee swing, torso bounce + sway + lean, mop and bucket trailing swings.
  - Row 1 — **Idle**, frames 8–15, 8 frames @ 6 fps (1.333 s loop): breathing, gentle bucket
    sway, violet mop-wash glow pulse, one-frame blink on frame 5.
- Generator: `tools/generate_janitor_anim.py` (reuses `tools/generate_janitor_rework.py` drawing
  code; two optional pose hooks were added there with identity defaults).
- Validation: `tools/verify_janitor_anim.py --check-regen`.
- Animated preview (local): `http://127.0.0.1:8770/work/janitor_anim/index.html`.

## Out of scope for this pass
- Wiring into `scripts/entities/player.gd` (Sprite3D `hframes=8`, `vframes=2`, walk/idle switch).
  That is a separate code pass after this asset is approved; until then the live game keeps using
  the static `assets/sprites/janitor.png`.
- Dash and mop-attack frames (planned for a later pass).

## Notes for review
- All frames share one fixed crop window, so feet baseline and horizontal anchor never drift.
- Because the crop window must contain the full motion range (mop swing, aura, lifted leg), the
  character sits about 6% smaller inside its cell than in the static `janitor.png`. The player
  wiring pass compensates with a matching height factor so the on-screen size stays the same.
- Flipping for left/right movement is left to the existing `Sprite3D.flip_h`.
