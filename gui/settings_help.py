"""Plain-language help for every setting (tooltips and the settings search).
Each entry: what it does, then what changes when you raise or lower it."""

HELP = {
    # --- part ---------------------------------------------------------------
    "shape": "What you are printing: a flat plate (rectangle, triangle, hexagon, circle), a hollow "
             "shell that grows upward (cylinder, tube, sphere, dome…, or a wind turbine blade standing "
             "on its root), the overhang test, a 3D model from a file (STL), or a board you drew in "
             "Board (Custom Outline).",
    "width": "How wide the flat part is (left to right). For a hexagon or circle this is the diameter.",
    "height": "How deep the flat part is (front to back on the bed). This is NOT the thickness; "
              "thickness comes from Layers x Layer height.",
    "include_boundary": "Adds one extra loop of fibre right along the outer edge of every layer. "
                        "Gives a clean, strong edge; costs a little fibre.",
    "custom_outline": "The board shape (and its holes) you drew in Board. "
                      "Click Edit… to change it.",
    "stl_path": "The 3D model to print. It is cut into flat slices, one per layer, and each slice is "
                "filled with fibre.",
    "stl_scale": "Makes the model bigger or smaller. Use 25.4 if the file was drawn in inches, "
                 "10 for centimetres, 1000 for metres. 1 = the file is already in millimetres.",
    "stl_islands": "When a slice has several separate pieces (e.g. table legs), or holes cut a custom "
                   "outline into pieces: off = only the biggest piece gets fibre; on = all pieces, "
                   "with the fibre stretched across the gaps between them (snip those bridges after "
                   "curing).",
    "stl_closing_radius": "Repairs tiny cracks in the model's slices: gaps narrower than about twice "
                          "this are closed. Raise it for a messy model; lower it if real thin slots vanish.",
    "stl_stitch": "Repairs holes in a broken model: open edges closer than this are joined. Raise it "
                  "for badly broken files; 0 turns the repair off.",
    "base_radius": "How wide the shell is: its outer radius (or the radius of the overhang test's base; "
                   "for a wind turbine blade or hub with a Round root, the root's radius).",
    "stem_height": "How tall the shell is (for the wind turbine blade: its length above the root; for the "
                   "overhang test: the top of its stem, measured from the bed).",
    "blade_chord": "Wind turbine blade: the airfoil's chord (leading to trailing edge) where the blade is "
                   "widest, 30 % of the way up the blade; the root blends into it below that.",
    "blade_tip_chord": "Wind turbine blade: the chord at the tip. The chord narrows evenly from the widest "
                       "point to the tip.",
    "blade_thickness": "Wind turbine blade: how thick the airfoil is, as % of its chord (a NACA airfoil with "
                       "2 % camber). Thicker = stiffer and easier for the fibre; real blades run about 15-25 %. "
                       "The trailing edge is cut blunt so the fibre can turn round it at the Min bend radius.",
    "blade_twist": "Wind turbine blade: how far the airfoil is turned at its widest point, falling to 0 at "
                   "the tip (most of the turn near the root, as on real blades).",
    "blade_pitch": "Wind turbine blade: the angle the whole airfoil is set at against the root's flat faces, "
                   "which sit flat on the hub: its leading edge turned into the wind. Built into the print, so "
                   "every blade comes out the same.",
    "blade_root_shape": "Wind turbine blade and hub: the root the hub's two discs clamp. Rectangle: flat faces "
                        "sit on the discs, so it grips over its whole face and cannot turn. Square: the same, "
                        "Root width on every side (the discs are that far apart). Round: a circle (Outer radius); "
                        "you set each blade's angle by hand when you clamp it.",
    "blade_root_length": "Wind turbine blade and hub: how long the straight root is, below the blade. The hub's "
                         "discs clamp all of it, so longer = a firmer grip but a taller print.",
    "blade_root_width": "Wind turbine blade and hub: the rectangular root's width along the chord (a square "
                        "root's side). It lies flat on the hub's discs, with a screw on either side of it.",
    "blade_root_thickness": "Wind turbine blade and hub: the rectangular root's thickness: the gap between the "
                            "hub's two discs.",
    "hub_blades": "Wind turbine hub: how many blades it holds, evenly spaced round it.",
    "hub_shaft": "Wind turbine hub: the hole in the middle for the generator's shaft (printed; the fibre runs "
                 "round it). The shaft coupler bolts to the back disc.",
    "hub_screw": "Wind turbine hub: the clamp screws' size (M4 = 4 mm). Two per blade, beside its root, through "
                 "both discs. Their holes are drilled after curing; the slice notes and the kit's template say "
                 "where.",
    "hub_thickness": "Wind turbine hub: how thick each of its two discs is. Thicker = stiffer, longer to print.",
    "disc_radius": "Radius of the overhang test's top disc (how far it sticks out).",

    # --- pattern & layers -------------------------------------------------------
    "infill_type": "How the fibre is laid in each layer. Spirals (Spiral, Double spiral, Corner-step "
                   "spiral) go round and round following the outline - smooth, few tight turns. Zigzags "
                   "(Back and forth, Diagonal 45°) lay straight lines at an angle and turn back at the "
                   "edges - stiff in one direction, many tight turns. Auto tries them all "
                   "on each layer (zigzags in several directions too) and keeps the one that never "
                   "crosses itself or a hole, bends least below the min bend radius and covers most; "
                   "the notes say what it chose.",
    "tracks_per_layer": "How many rounds of fibre each layer gets (spirals), or how thick the wall of "
                        "a shell is. More = stronger and heavier; fewer = faster, lighter, hollow "
                        "in the middle.",
    "fill_solid": "Ignore Tracks per layer and fill every layer completely (as many rounds as fit).",
    "fill_centre": "Spirals (Spiral, Corner-step spiral) leave the middle of each layer empty: no ring fits "
                   "inside twice the min bend radius. On: that middle is filled with short back-and-forth "
                   "lines. Their turns are tighter than the bend radius, so the fibre is slowed there. Use "
                   "with Fill solid for a fully covered layer (not on a first layer that starts in the "
                   "middle under zigzag layers).",
    "zigzag_respect_radius": "Zigzag patterns turn 180° between neighbouring lines, which is much tighter than "
                             "the min bend radius when the lines are one Track gap apart (the fibre is slowed "
                             "there). On: the turns keep the bend radius instead. Lines are then about twice "
                             "the bend radius apart, and each layer at the same angle is moved over by one "
                             "Track gap, so a few layers together fill the area.",
    "strict_bend_radius": "No fibre bend tighter than the min bend radius anywhere: zigzag turns, the joins "
                          "between runs, the double spiral's centre turn, Fill centre lines and the climbs "
                          "between layers. A bend that cannot keep the radius is replaced by a curve at the "
                          "radius, or that spot is left empty and listed in the notes ('left empty because "
                          "of the bend radius'). Zigzag lines are then about twice the bend radius apart "
                          "(a few layers fill the area), Fill centre lays one line per layer. Off: tight "
                          "bends are printed slowly and only warned about. On for new projects; projects "
                          "saved before it existed open with it off.",
    "fill_pockets": "Auto pattern only. Spots that every layer so far left empty (the hollow middle of "
                    "spirals, corners, round holes) stack up into a void through the whole part. On: each "
                    "layer's pattern is chosen partly by how much of those spots it covers, so layers take "
                    "turns to fill them. A layer may then cover a little less itself. The notes and the 3D "
                    "view (Cavities) show the spots left empty in every layer.",
    "edge_rings": "Layer recipe, flat parts with a zigzag, Double spiral or Auto pattern. This many fibre rings run along "
                  "the outline (bending round the holes) before the pattern fills the middle, or after it on "
                  "the layers that run outward. The rings give the edge continuous fibre in the outline's "
                  "direction; the middle keeps the layer's fibre angle. Off = the pattern alone (Edge loop "
                  "still adds one ring). With Auto, each layer also weighs that many "
                  "rings round a zigzag or double-spiral middle, and lays it where it scores best.",
    "wrap_holes": "Layer recipe, Custom Outline with holes, two layers or more. A layer ends by spiralling "
                  "into a hole (Hole rings laps round it) and the next layer starts by spiralling out of the "
                  "same hole, turning the same way, so the hole gets full fibre laps with no cut and no "
                  "travel. Each wrap takes two layers: Bolt holes are wrapped first, every hole in turn when "
                  "none is listed. A layer whose wrap would cross its own fibre wraps no hole (see the notes).",
    "hole_rings": "How many fibre laps a wrapped hole gets on each of its two layers (the first lap one "
                  "Track gap from the hole's edge; a hole too small for the bend radius gets its first lap at "
                  "the bend radius from its centre).",
    "bolt_holes": "Hole numbers (1 = the first hole drawn in Board) that carry a bolt or a load: "
                  "Wrap holes wraps these first, and only these. Empty = every hole in turn.",
    "drill_holes": "Custom Outline: hole numbers (1 = the first hole drawn) that are printed over and "
                   "drilled after curing, for small holes the fibre cannot bend round. Drilling cuts the "
                   "fibre at the hole, so use it for holes that carry no load.",
    "first_layer_infill": "Pattern for the first layer and for the solid bottom/top layers. Spirals "
                          "fill closest to the edge (fullest base); zigzag line ends must stay a bend "
                          "radius away from the edge.",
    "solid_bottom_layers": "How many layers at the bottom are filled completely (skins), whatever the "
                           "other layers do. 1 = a closed, flat base that sticks well to the bed (what "
                           "'First Layer Solid' used to do). On an imported model, every place where the "
                           "part has a bottom surface (an overhang) gets them too. Off = the first layer "
                           "is laid like the others.",
    "solid_top_layers": "How many layers at the top are filled completely: a closed, smooth top "
                        "surface. On an imported model, every place where the part has a top surface "
                        "(the top of a base under thinner walls) gets them too.",
    "first_layer_min_coverage": "Warn me if the first layer is less covered with fibre than this "
                                "(0 = don't check). Tight bends can't reach the very corners, so "
                                "100 % is rarely possible.",
    "layers": "How many flat layers are stacked. Thickness = layers x layer height.",
    "load_angle": "The direction the part is loaded in, as an angle in the bed's XY plane. The layup "
                  "(and every height range's) is measured from it, so a 0 degree layer runs along the "
                  "load. 0 = along X.",
    "height_ranges": "From one height to another (mm above the first layer), other settings: entries "
                     "separated by ';', each 'from-to:' then any of a pattern (archimedean, fermat, "
                     "serpentine, hatch, corner, auto), 'layup a/b/...', 'edge N' (Edge rings) and "
                     "'solid' or 'sparse'. E.g. '0-1: solid, edge 2; 1-20: serpentine, layup 45/-45' "
                     "for a stiff flange at the bottom. The first range that holds a layer applies; "
                     "layers outside every range keep the part's settings.",
    "layup_seq": "The direction of the fibre in each layer, in degrees, repeating: e.g. 0, 90 "
                 "crosses the layers for strength both ways; 0, 45, 90, -45 is strong in every "
                 "direction. Only zigzag patterns have a direction.",

    # --- placement -----------------------------------------------------------------
    "start_x": "Where the part sits on the bed, left to right.",
    "start_y": "Where the part sits on the bed, front to back.",
    "track_gap": "Distance between neighbouring fibre lines (centre to centre), about the width of "
                 "the fibre tow. Smaller = denser and stronger but slower; larger = gaps between lines.",
    "z_offset": "How high the nozzle is above the bed for the first layer (stand-off distance). Too low "
                "scrapes, too high and the fibre doesn't stick.",

    # --- material ---------------------------------------------------------------------
    "needle_dia": "Inside diameter of the resin needle.",
    "layer_height": "Thickness of one layer (and how thinly an STL model is sliced). Thinner = finer "
                    "but more layers and longer prints.",
    "e_mult": "Resin amount multiplier. Raise it if the fibre looks dry, lower it if resin pools.",
    "density": "Density of the liquid resin, in g/cm³ as data sheets give it (water is 1.0).",
    "weight": "How heavy the fibre tow is per length, in tex (grams per kilometre). With Resin flow it sets "
              "how much resin each millimetre of fibre gets: a heavier tow gets less. The starting value "
              "is the one the resin flow was tuned with, so change the two together.",

    # --- speed & flow ---------------------------------------------------------------------
    "v_max": "Fastest printing speed, used on straight runs. Faster = shorter prints but less time "
             "for the fibre to settle.",
    "v_min": "Slowest speed in the tightest bends. Lower = gentler on the fibre in curves.",
    "accel": "How quickly the head speeds up. Higher = snappier but harder on the fibre.",
    "decel": "How quickly the head slows down before a bend.",
    "p_advance": "Resin pressure takes a moment to change. This starts changing the flow this many "
                 "millimetres early, so speed-ups and slow-downs don't leave blobs or dry spots.",
    "pa_table": "Measured pressure advance at several speeds, as speed:advance pairs (from the "
                "pressure-advance calibration coupon), e.g. 5:1.0, 10:3.0. Leave empty to use the "
                "single value above.",
    "pump_stall_floor": "The pump never runs slower than this, because below it the resin stops "
                        "flowing reliably. Measure it with the pump-floor calibration coupon.",
    "min_radius": "Tightest bend the fibre may take without breaking or kinking. Bigger = safer for "
                  "the fibre but corners and small details can't be reached.",
    "uv_dose": "UV energy the resin needs to cure as it is laid (from the resin's data sheet or the UV "
               "dose ladder). With LED irradiance and LED spot length set, every speed is capped so "
               "the tow passes the LED slowly enough to get it: speed <= irradiance x spot / dose. "
               "Off = no cap.",
    "uv_irradiance": "Irradiance of the head's UV LED at the tow (measure it with a radiometer).",
    "uv_spot": "Length of the LED's spot along the path: how long each point of the tow stays lit.",

    # --- seams & transitions -----------------------------------------------------------------
    "anchor_length": "A short straight start before the part begins, to grip the fibre to the bed.",
    "transition_angle": "When moving up to the next layer, how steeply the nozzle may climb. Lower = "
                        "gentler climb, needs more room.",
    "seam_trim_length": "How much is cut off each layer's end to make room for the climb to the next "
                        "layer.",
    "seam_stagger": "Turn each layer's start point by this angle so the starts (where the fibre steps up "
                    "a layer) don't line up into one weak seam (137.5° spreads them evenly). Round "
                    "shells, and flat Spiral parts (the spiral is twisted a little; at most 20° "
                    "per ring).",

    "brim_rings": "Wind turbine blade: extra fibre rings round the first layer, flat on the bed, laid first and "
                  "leading straight into the part in the same stroke. A part one track thick grips the bed far "
                  "better with a brim. Trim it off after curing. Off = no brim.",
    "adaptive_layers": "Z shells (cylinders, tubes, spheres, domes, cones, the blade and the hub): each layer a "
                       "little taller than the one before (Layer height step), from Layer height up to Layer height "
                       "limit. Layers of exactly the same height can stack up taller than planned and meet the "
                       "nozzle. Each layer's resin follows its height. The notes say how many layers it made.",
    "layer_height_step": "Adaptive layer height: how much taller each layer is than the one before, in percent (1 % "
                         "of 0.2 mm = 0.002 mm). Negative: each layer a little thinner.",
    "layer_height_limit": "Adaptive layer height: the layer height stops changing once it reaches this.",

    # --- holds & pauses ------------------------------------------------------------------------------
    "hold_points": "Stops on the one continuous stroke, any part: entries separated by ';', each the "
                   "height in mm above the first layer, ':', then a hold time and/or 'cut'. E.g. "
                   "'40: 20 s; 80: 30 s, cut; 120: cut'. A hold time keeps the head still there with the UV "
                   "on, so the tow cures where it lies. 'cut' then turns the UV off and pauses the printer "
                   "(M0) so you can cut the fibre there; resuming turns the UV back on and tacks the tow "
                   "before the stroke goes on. The slice notes say where each hold landed.",
    "clean_by_distance": "Stop every so many metres of fibre path to clean the nozzle: the UV goes off, the head "
                         "stays exactly where it is for Pause length, then the UV comes back on and tacks the tow.",
    "clean_every_m": "Pause by distance: metres of fibre path between cleaning pauses.",
    "clean_by_time": "Stop every so many minutes of printing to clean the nozzle: the UV goes off, the head stays "
                     "exactly where it is for Pause length, then the UV comes back on and tacks the tow.",
    "clean_every_min": "Pause by time: minutes of printing between cleaning pauses.",
    "clean_pause_s": "How long each cleaning pause lasts (UV off, head still), in seconds.",

    # --- mushroom ----------------------------------------------------------------------------
    "v_z": "Speed of the overhang test's vertical pull.",
    "v_overhang": "Speed on the overhang test's sticking-out disc, and on an STL part wherever the fibre "
                  "runs over a slice's overhang (nothing under it).",
    "overhang_span": "STL parts: fibre that runs further than this over a slice's overhang (nothing "
                     "under it) is reported, as the tow may sag there.",
    "dwell": "Pause at the top of the overhang test's stem so the UV light can cure it.",

    # --- G-code start -------------------------------------------------------------------------
    "uv": "UV light brightness while printing, in percent of full power (the G-code sends 0-255).",
    "purge_e": "How much resin is pushed out before the print to clear the needle.",
    "purge_f": "How fast that purge is pushed, in mm/s (the G-code sends mm/min).",
    "travel_f": "Speed of the first move to the start point, in mm/s (the G-code sends mm/min).",

    # --- machine ---------------------------------------------------------------------------------
    "bed_x": "Usable bed width of your printer (left to right).",
    "bed_y": "Usable bed depth of your printer (front to back).",
    "z_max": "Highest the nozzle can go.",
    "bed_margin": "Keep the print this far from the bed edges when it is moved to fit.",
}

# The rows that edit two settings at once (task 8.5, `cfrp_app.schema.MERGED`).
MERGED_HELP = {
    "fill": "How many rounds of fibre each layer gets (spirals), or how thick the wall of a shell is. "
            "More = stronger and heavier; fewer = faster, lighter, hollow in the middle. Below 1: solid, "
            "every layer filled completely (as many rounds as fit; not on a shell).",
    "bend": "Strict: no fibre bend tighter than the min bend radius anywhere (zigzag turns, joins between "
            "runs, the double spiral's centre turn, Fill centre lines, the climbs between layers). A bend "
            "that cannot keep the radius becomes a curve at the radius, or that spot is left empty and "
            "listed in the notes. Zigzag turns only: just the zigzag turns keep the radius (lines about "
            "twice the bend radius apart; layers at the same angle are moved over by one Track gap). "
            "Allow tighter: tight bends are printed slowly and only warned about.",
    "growth": "Z shells (cylinders, tubes, spheres, domes, cones, the blade and the hub): tick to make each "
              "layer a little taller than the one before, by this percent (1 % of 0.2 mm = 0.002 mm; "
              "negative: a little thinner), from Layer height up to Layer height limit. Layers of exactly "
              "the same height can stack up taller than planned and meet the nozzle.",
    "pause_distance": "Stop every so many metres of fibre path to clean the nozzle: the UV goes off, the "
                      "head stays where it is for Pause length, then the UV comes back on and tacks the "
                      "tow. Off: no pauses by distance.",
    "pause_time": "Stop every so many minutes of printing to clean the nozzle: the UV goes off, the head "
                  "stays where it is for Pause length, then the UV comes back on and tacks the tow. Off: "
                  "no pauses by time.",
}

DIW_HELP = {
    "print_mode": "What to print: Structural = carbon-fibre board AND the electronics on top; "
                  "Fibre only = just the board; Electronics only = just the ink, on a part that "
                  "already exists (set Surface height).",
    "nozzle": "Inside diameter of the ink needle.",
    "line_width": "How wide one printed ink line is (usually a bit wider than the needle).",
    "layer_height": "How thick one ink layer is.",
    "conductor_layers": "How many layers of conductive ink are stacked. More = lower resistance, "
                        "thicker traces.",
    "dielectric": "Print an insulating layer under the traces. Carbon fibre conducts electricity, "
                  "so without it every trace would short through the board.",
    "dielectric_layers": "How many insulating layers. More = safer insulation.",
    "dielectric_margin": "How far the insulation reaches beyond each trace.",
    "encapsulate": "Cover the traces with a protective layer afterwards (pads stay open for soldering).",
    "encapsulation_layers": "How many protective layers.",
    "clearance": "Smallest allowed gap between traces of different signals. Ink spreads a little, "
                 "so too-close traces can touch.",
    "edge_clearance": "Keep ink at least this far from the board edge and from holes.",
    "speed_conductor": "Printing speed for conductive ink.",
    "speed_dielectric": "Printing speed for insulating ink.",
    "travel_speed": "Speed when moving between lines with the ink off.",
    "z_hop": "Lift the needle by this much when moving between lines, so it doesn't drag through wet ink.",
    "dispense": "Pneumatic = the ink is pushed by air and switched on/off by a valve command; "
                "Volumetric = a syringe pump driven like an extruder (E axis).",
    "dispense_on": "Printer command that opens the ink valve.",
    "dispense_off": "Printer command that closes the ink valve.",
    "on_delay": "Wait this long after opening the valve before moving, so the ink is flowing.",
    "off_delay": "Wait this long after closing the valve, so the line ends cleanly.",
    "e_per_mm3": "Volumetric only: how many E units push out 1 mm³ of ink.",
    "tool_select": "Printer command that selects the ink head (e.g. T1).",
    "tool_offset": "How far the ink needle sits from the fibre nozzle (X, Y, Z), so both print in "
                   "the same place.",
    "pause_before": "Pause before the ink starts so you can cut the fibre and mount the ink head.",
    "resistivity": "How well the cured ink conducts (Ω·mm). Silver ~0.00004, carbon ~0.1. Used to "
                   "estimate each trace's resistance.",
    "cured_ratio": "How much thinner the ink gets when it dries/cures (0.5 = half the wet height).",
    "carbon": "Tick when the board is carbon fibre (it conducts): the checks then insist on the "
              "insulating layer.",
    "surface_z": "Electronics only: height of the top of the part you print onto.",
    "ink_preset": "Fill in typical values for a conductive ink (silver, carbon, liquid metal, copper). "
                  "Then fine-tune with a test print.",
    "diel_preset": "Fill in typical values for the insulating ink (UV-curable, epoxy, silicone).",
    "stop_early": "Close the valve this far before each line ends: the ink still in the needle finishes "
                  "the line instead of leaving a blob. Raise it if line ends are fat.",
    "prime_e": "Push a little extra ink at the start of each line so it starts full. Raise it if line "
               "starts are thin.",
    "retract_e": "Pull the ink back a little at each line end so it stops cleanly. Raise it if ink "
                 "strings between lines.",
    "uv_cure": "Switch the UV light on after each ink layer to harden it before the next one.",
    "uv_cure_s": "How long each UV cure lasts.",
    "uv_on": "Printer command that switches the UV light on.",
    "uv_off": "Printer command that switches the UV light off.",
    "embed_after": "Embedded mode: after which fibre layer the electronics are printed (the rest of the "
                   "layers go on top). 'middle' = half way.",
    "spread_factor": "How much wider a line gets after it is laid, as the ink flows out (1 = not at all). "
                     "Measure a printed line and divide by Line width. Lines are then spaced and kept "
                     "inside the edges by the spread width, and the checks use it.",
    "min_insulation_overlap": "How far conductive ink must stay inside the insulation's edge. Ink that "
                              "spreads past the edge touches the carbon fibre and shorts through it.",
    "max_current_density": "How much current each mm² of cured ink may carry before it gets too warm. "
                           "Sets every wire's 'carries up to' figure; give a wire a Current to check it.",
    "layer_wait": "Pause after each ink layer so solvent inks dry before the next layer goes on top "
                  "(0 = no pause). UV inks use UV cure instead.",
    "bridge_layers": "Insulation layers printed where a crossover (level-2) wire crosses another net.",
    "insulation_coverage": "Under the wires: insulation only where there is ink (plus the margin) - less "
                           "material, faster. Whole board: insulation over the entire top surface (minus "
                           "holes and the edge) - an even, sealed surface. The Layers tab can set this per "
                           "layer.",
    "bridge_margin": "How far the crossover insulation reaches past the crossing on every side.",
}
