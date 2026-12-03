# Designing a structural PCB, step by step

A *structural PCB* is a carbon-fibre board that is also a circuit board: the
fibre makes it strong, and conductive ink printed on top makes the wires.
You draw it in the **Board** workspace (Ctrl+3). Start in **Simple** (top of
the left panel); switch to **Advanced** only when you need a tool or setting
Simple hides. **How to…** above the board repeats these steps.

The board and the part are one shape. Board opens on the part set in
**Prepare** (a plate, disc, hexagon, triangle or custom outline), and
changing its size there moves the board's edge. Changing the board's edge
or holes here makes the part that outline (*Custom Outline*, with the holes
and their bolt / drill marks), so the fibre steers round the holes you
place. Moving parts and wires leaves the part alone. One **Ctrl+Z** takes
back an edit in both places.

## The 6 steps (Simple)

1. **Board.** Type the width and height, keep *Rounded corners* ticked (the
   fibre can't follow sharp corners), press **Make board**.
2. **Holes.** Press **Add 4 corner holes** for M3 screws, or **Place a hole…**
   and click where one goes. The fibre automatically steers round holes.
3. **Parts.** Drag a part from the list (LED, resistor, connector, sensor…)
   and drop it on the board. Or click it in the list, then click the board.
4. **Wires.** Pick a width (*Normal* is fine; *Wide* for power), press
   **Draw wire**, click on a pad, click wherever the wire should bend, and
   double-click on the other pad. A wire takes its name (net) from the pad it
   starts on, so the checker knows which wires belong together.
5. **Move & rotate.** Click anything to select it (it turns blue). Drag to
   move it, press **R** to turn it 90° (Shift+R the other way), **Delete** to
   remove it, **Ctrl+Z** to undo (or Edit > Undo). Right-click for Copy,
   Paste, Duplicate, Rotate 90° and Delete. A part's pads always move together.
6. **Check & print.** The *Checks* panel says in plain words whether anything
   touches or is too close to an edge or hole. Fix anything red. Choose what
   to print and press **Slice** in the bar (F5):
   - *Structural*: the fibre board and the electronics on top.
   - *Fibre board only*: just the board (add the electronics later).
   - *Electronics only*: just the ink, on a part you already have.

The 3D view then shows the fibre (grey core in amber resin) and the ink
(insulation green, conductive ink silver) in Preview; **Export G-code…** in
the bar saves it.

## Faster ways

- **Let it draw the wires.** Give pads the same net (draw one wire, import a
  netlist, or type a net in Advanced): dashed lines show what still needs
  connecting. Press **Auto-route** and the wires are drawn for you, keeping
  clear of other wires, holes and the edge. Anything it cannot reach is named
  under the canvas.
- **Select many.** Shift+click adds to the selection; drag on an empty part of
  the board to select everything inside the rectangle; Ctrl+A selects all.
  Move, rotate and delete then act on all of them. Ctrl+C / Ctrl+V copy and
  paste (copied parts get new names), Ctrl+D duplicates.
- **Change a shape.** Click a wire, an area or the board edge: white squares
  appear on its corners. Drag one to move it, double-click an edge to add a
  corner, right-click a corner to remove it.
- **Import.** *Import / export* reads a board outline (and holes) from a DXF
  drawn in any CAD program, or a netlist (`ref,pin,net` lines or
  `NET: R1.2 D1.1`) to tell which pads connect. Export DXF sends the outline
  and wires back to CAD.
- **Inks.** Pick your ink in step 6 (silver, nanoparticle silver, carbon,
  liquid metal, copper): line width, speed and resistance follow.
- **Electronics inside the board.** Print mode *Embedded* prints part of the
  fibre, then the electronics (insulated below and above), then the rest of
  the fibre on top, leaving a window over every pad. The printer pauses twice:
  to cut the fibre and mount the ink head, and to re-thread the fibre.
- **Report.** File > Export > *Report…* saves a page with the print time,
  materials, every check, coverage per layer and each wire's resistance.

## Good to know

- **Carbon fibre conducts electricity.** The slicer prints an insulating layer
  under every wire for you; keep it on (Advanced > *Insulate under the ink*).
  *Board is carbon fibre* is ticked for you in every print mode that prints the
  fibre board; only *Electronics only* asks, since the part under the ink may
  be anything.
- **Keep wires apart.** About 0.5 mm between different wires, 1 mm from the
  board edge and from holes; the checker warns you otherwise.
- **Resistance.** Each wire's length and approximate resistance are listed
  under *Checks*. Wider or more ink layers = lower resistance.
- **Sensors are just wires.** The strain gauge, heater, touch electrodes and
  coil in the parts list are wire patterns; drag them on like any part.
- **Save your design** with File > Save: the project keeps the board with the
  part. *Import / export* > *Save board file…* / *Open board file…* moves a
  board on its own (`.spcb.json`) between projects.

## Advanced mode

The left panel is grouped:

- **Tools**: Select / move, Square board, Rounded board, Free-shape board,
  Hole, Wire, Pad, Zone, Part. The highlighted button is the active tool; the
  line under the canvas says what to do next.
- **New item settings**: grid, wire width, net name (empty = automatic), hole
  diameter, pad size and shape, zone kind (filled ink / extra insulation / no
  ink), which part and at what angle, and its name.
- **Sensors**: strain gauge, interdigitated electrodes and coil with your own
  dimensions.
- **Selection**: Rotate 90° (R; Shift+R the other way), Duplicate, Delete;
  Copy and Paste are on the right-click menu.
- **Print**: what to print; Slice in the bar slices it.

On the right, *Checks* lists problems and each wire's resistance and how much
current it can carry, and *Ink settings* (Advanced) holds
the full ink process (needle, line width and how much it spreads, layer counts,
speeds, valve commands and delays or syringe E-steps, drying wait between
layers, tool command and head offset, resistivity, current limit, surface
height, crossover insulation). Hover over any setting to see what it does.
A printer with two ink heads (insulation in one, silver in the other) is set
with `heads` in the ink process or project file; each head has its own tool
command, offset, valve commands and UV cure, and the G-code pauses to change
heads between their layers. Ink settings cannot edit heads yet: it keeps
them and greys out the one-head fields.

### Crossing wires (crossovers)

Two different signals cannot touch, but one wire can jump over another:

1. Tick **Crossover (level 2)** under *New item settings* before drawing the
   wire (or select a wire and set *Level* to 2).
2. Draw it across the other wire. The editor shows it in pink, with a green
   patch where it crosses: that patch is insulation printed between the two.
3. A level-2 wire still connects to its own net where it touches it (its pads,
   its own wires). It may **not** cross another net's pad, because the pad
   must stay bare for the part; the checks say so in red.

*Auto-route* uses a crossover by itself when a connection has no way round.
The printer lays the lower wires, then the insulating patches, then the
level-2 wires, which climb gently over each patch and come back down after it.

### Setting each ink layer (Layers tab)

The *Layers* tab lists the ink layers in print order (top row first). With
**Set each layer myself** off it shows what the layer counts in *Ink settings*
give (greyed). Tick it to:

- add layers (**+ Insulation**, **+ Ink**, **+ Cover**), remove them, or move
  them earlier / later;
- choose what each insulation or cover layer covers: **under the wires** or the
  **whole board**, and for ink layers the wire **level** (2 = crossover wires);
- select a row and set its fill (lines at an angle, or rings following the
  edge), angle, height, speed, and **UV cure after this layer**;
- untick a row to skip it without deleting it.

Crossover insulation is added by itself before the first level-2 ink layer.
To insulate the whole top of the board without editing layers, set
*Insulation covers* to **whole board** in *Ink settings*.

### Current, parts and drying

- Select a wire and give it a **Current** (A): the checks warn if it would
  overheat and say how wide it should be. *Voltage drop* shows what it costs.
- A small orange dot marks **pin 1** of every part. A two-pin part whose pins
  are on the same signal is flagged: it is shorted out (usually rotated or
  wired wrong).
- Solvent inks: set **Dry between layers** so each ink layer dries before the
  next goes on (UV inks: use UV cure instead).
- If your lines come out wider than drawn, measure one and set **Bead spread**
  (printed width / line width): spacing, edges and checks then use the real
  width.

## What the slicer guarantees

- Ink is never printed off the board or over a hole, even if you place a wire
  there (the checker tells you how much was left out and why).
- With insulation on, every bit of conductive ink sits on insulation, and the
  checks warn where it comes closer to the insulation's edge than *Ink inside
  insulation*.
- Nothing is printed below ink that is already there (crossover wires climb
  over their insulation).
- The fibre steers round every hole; no fibre crosses a hole.
