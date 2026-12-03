"""G-code for the DIW head (Marlin-style). Travel G0 with no flow; each
extrusion run opens the valve (pneumatic: dispense_on + dwell) or advances
E by the bead volume (volumetric); the head's offset applied to every
move. With several ink heads (DiwConfig.heads) each layer is printed by its
ink's head: before the first move toward a layer of another head the ink
stops, the layer just printed is cured by its own head, the gantry lifts,
the printer pauses for the change (head.pause) and selects the new head."""
from __future__ import annotations

from .config import DiwConfig


def compile_diw_gcode(trajectory, cfg: DiwConfig, name="board", standalone=True) -> str:
    # The head for every point: an extruding point's own; a travel point's is the next
    # extruding point's (the head moves to its own next line); after the last, the last's.
    head_at = [None] * len(trajectory)
    nxt = None
    for i in range(len(trajectory) - 1, -1, -1):
        if trajectory[i].get('extruding'):
            nxt = cfg.head_for(trajectory[i]['feature'])
        head_at[i] = nxt
    last = next((h for h in reversed(head_at) if h is not None), None) or cfg.head_for("conductor")
    head_at = [h or last for h in head_at]
    head = head_at[0] if head_at else cfg.own_head
    ox, oy, oz = head.tool_offset
    lw, lh = cfg.line_width_mm, cfg.layer_height_mm
    counts = {}
    for p in trajectory:
        if p.get('extruding'):
            counts.setdefault(p['feature'], set()).add(p['layer'])
    cure_after = {p['layer'] for p in trajectory if p.get('cure_after')}
    out = [
        "; ==========================================",
        "; DIW STRUCTURAL ELECTRONICS",
        f"; Design          : {name}",
        f"; Nozzle / bead   : {cfg.nozzle_mm:g} mm / {lw:g} x {lh:g} mm",
        f"; Layers          : dielectric {len(counts.get('dielectric', ()))}, "
        f"conductor {len(counts.get('conductor', ()))}, encapsulation {len(counts.get('encapsulation', ()))}"
        + (f", crossover {len(counts['crossover'])}" if counts.get('crossover') else ""),
        f"; Dispense        : {cfg.dispense}",
        *(["; Ink heads       : " + "; ".join(f"{h.name} {h.tool_select} ({'+'.join(h.inks)})" for h in cfg.heads)]
          if len(cfg.heads) > 1 else []),
        *([f"; Bead spread     : x{cfg.spread_factor:g} (printed {cfg.bead_mm:g} mm)"] if cfg.spread_factor != 1.0
          else []),
        "; ==========================================",
    ]
    if standalone:
        out += ["G28 ; Home all axes", "G90 ; Absolute positioning"]
    if cfg.pause_before:
        out.append("M0 Cut the fibre tow and mount the DIW head, then resume ; PAUSE")
    if head.tool_select:
        out.append(f"{head.tool_select} ; " + (f"{head.name} head" if len(cfg.heads) > 1 else "DIW head"))
    out.append("G90")
    if cfg.dispense == "volumetric":
        out += ["M83 ; relative E", "G92 E0"]
    # Remaining run length at every point (for closing the valve early).
    remaining = [0.0] * len(trajectory)
    run = 0.0
    for i in range(len(trajectory) - 1, -1, -1):
        p = trajectory[i]
        if not p['extruding']:
            run = 0.0
            continue
        remaining[i] = run
        run += p['dist']
    flowing = False
    valve_open = False
    layer = None
    feature = None
    cured = None                       # the layer already cured by its head before a head change
    for i, p in enumerate(trajectory):
        if head_at[i] != head:
            new = head_at[i]
            if valve_open and cfg.dispense == "pneumatic":
                out.append(f"{head.dispense_off} ; ink off")
                valve_open = False
            flowing = False
            if layer is not None and (cfg.uv_cure_between_layers or layer in cure_after):
                out += _cure(head)
                cured = layer
            q = trajectory[i - 1] if i else p
            out.append(f"G0 Z{q['z'] + oz + 10.0:.3f} ; lift clear to change heads")
            if new.pause:
                out.append(f"M0 Mount the {new.name} head ({new.tool_select or 'no tool command'}), "
                           f"then resume ; PAUSE")
            if new.tool_select:
                out.append(f"{new.tool_select} ; {new.name} head")
            head = new
            ox, oy, oz = head.tool_offset
        x, y, z = p['x'] + ox, p['y'] + oy, p['z'] + oz
        if p['extruding']:
            if p['layer'] != layer or p['feature'] != feature:
                if layer is not None and p['layer'] != layer and layer != cured and (cfg.uv_cure_between_layers
                                                                                     or layer in cure_after):
                    out += _cure(head)
                if layer is not None and p['layer'] != layer and cfg.layer_wait_s > 0:
                    out.append(f"G4 P{int(round(cfg.layer_wait_s * 1000))} ; let the ink layer dry")
                out.append(f"; LAYER {p['layer']} {p['feature']}")
                layer, feature = p['layer'], p['feature']
            if not flowing:
                if cfg.dispense == "pneumatic":
                    out.append(f"{head.dispense_on} ; ink on")
                    valve_open = True
                    if cfg.on_delay_ms:
                        out.append(f"G4 P{cfg.on_delay_ms}")
                elif cfg.prime_e:
                    out.append(f"G1 E{cfg.prime_e:.4f} ; prime")
            flowing = True
            f = p['v'] * 60.0
            if cfg.dispense == "volumetric":
                e = p['dist'] * lw * lh * cfg.e_per_mm3
                out.append(f"G1 F{f:.0f} X{x:.3f} Y{y:.3f} Z{z:.3f} E{e:.4f}")
            else:
                r1, r0 = remaining[i], remaining[i] + p['dist']
                if valve_open and cfg.stop_early_mm > 0 and r1 < cfg.stop_early_mm <= r0 and i > 0:
                    # close the valve exactly stop_early before the line end
                    q = trajectory[i - 1]
                    t = (r0 - cfg.stop_early_mm) / p['dist'] if p['dist'] > 1e-9 else 0.0
                    mx, my, mz = (q['x'] + (p['x'] - q['x']) * t + ox, q['y'] + (p['y'] - q['y']) * t + oy,
                                  q['z'] + (p['z'] - q['z']) * t + oz)
                    if t > 1e-6:
                        out.append(f"G1 F{f:.0f} X{mx:.3f} Y{my:.3f} Z{mz:.3f}")
                    out.append(f"{head.dispense_off} ; ink off (early)")
                    valve_open = False
                out.append(f"G1 F{f:.0f} X{x:.3f} Y{y:.3f} Z{z:.3f}")
        else:
            if flowing:
                if cfg.dispense == "pneumatic":
                    if valve_open:
                        out.append(f"{head.dispense_off} ; ink off")
                        valve_open = False
                    if cfg.off_delay_ms:
                        out.append(f"G4 P{cfg.off_delay_ms}")
                elif cfg.retract_e:
                    out.append(f"G1 E-{cfg.retract_e:.4f} ; retract")
            flowing = False
            out.append(f"G0 F{p['v'] * 60.0:.0f} X{x:.3f} Y{y:.3f} Z{z:.3f}")
    if flowing and cfg.dispense == "pneumatic" and valve_open:
        out.append(f"{head.dispense_off} ; ink off")
    if layer is not None and layer != cured and (cfg.uv_cure_between_layers or layer in cure_after):
        out += _cure(head)
    top = max((p['z'] for p in trajectory), default=0.0) + oz
    out += ["; --- DIW END ---", f"G0 Z{top + 10.0:.3f} ; Safe lift", "G0 X0 Y0 F3000 ; Park gantry",
            "M84 X Y Z E ; Disable steppers"]
    return "\n".join(out) + "\n"


def _cure(head) -> list[str]:
    return [f"{head.uv_cure_on} ; UV cure", f"G4 P{int(head.uv_cure_s * 1000)}", f"{head.uv_cure_off}"]
