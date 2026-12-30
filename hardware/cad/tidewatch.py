"""
TIDEWATCH - coastal / mangrove monitoring station enclosure
Parametric CadQuery model.  All dimensions in mm.

Parts
  1. body        - main IP-style box, louvered DHT11 radiation-shield pod, cable-gland holes
  2. bezel       - printed clamping frame that sits on top of the acrylic lid
  3. acrylic_lid - 5 mm clear acrylic (DXF for laser cutting + STL for preview)
  4. pole_mount  - socket that slides onto the 27 mm rod, bolts under the body
  5. probe_arm   - 2-piece split clamp on the rod holding turbidity + TDS probes
  6. cable_clip  - snap clip to run probe cables up the rod
"""
import cadquery as cq
import math, os

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")
os.makedirs(OUT, exist_ok=True)

# ---------------- parameters ----------------
PCB_W, PCB_L = 110.0, 160.0       # PCB footprint
PCB_T = 1.6
COMP_H = 50.0 - 1.6                # PCB stack is 50 mm total (11 x 16 x 5 cm)
CLR = 3.0                          # clearance PCB -> inner wall
WALL = 3.5
FLOOR = 4.0
STANDOFF_H = 12.0                  # room under PCB for gland nuts / pins
PCB_HOLE_INSET = 4.0               # PCB mounting holes from PCB edge (EDIT to match your board)

IN_W, IN_L, IN_R = PCB_W + 2 * CLR, PCB_L + 2 * CLR, 6.0          # 116 x 166
OUT_W, OUT_L, OUT_R = IN_W + 2 * WALL, IN_L + 2 * WALL, IN_R + WALL  # 123 x 173
BODY_H = math.ceil(FLOOR + STANDOFF_H + PCB_T + COMP_H + 4)          # 92

FLANGE_OUT = 10.0                  # top rim overhang (drip edge)
BODY_R = 16.0                      # softer outer corners (thicker corner walls)
FL_W, FL_L, FL_R = OUT_W + 2 * FLANGE_OUT, OUT_L + 2 * FLANGE_OUT, BODY_R + FLANGE_OUT  # 143 x 193, R26
FLANGE_H = 14.0                    # 10 mm 45deg chamfer + 4 mm straight

ACRYLIC_T = 5.0
BEZEL_T = 3.0
BEZEL_OPEN_W, BEZEL_OPEN_L, BEZEL_OPEN_R = IN_W + 4, IN_L + 4, IN_R + 2

LID_SCREW_OFF = 8.5                # screw line offset from inner cavity edge
INSERT_M3_D, INSERT_M3_DEPTH = 4.0, 6.5
INSERT_M4_D, INSERT_M4_DEPTH = 5.6, 9.0
M3_CLEAR, M4_CLEAR, M5_CLEAR = 3.4, 4.5, 5.4

GASKET_OFF, GASKET_W, GASKET_D = 4.0, 2.5, 1.5

GLAND_D = 12.7                     # PG7 / M12 cable gland
GLAND_Y = 62.0
GLAND_X = [-36.0, -12.0, 12.0, 36.0]   # turbidity, TDS, power/solar, breather/spare

POLE_D = 27.0
POLE_CLR = 0.8
MOUNT_BOLT = 22.0                  # (legacy separate mount)
BORE_D = POLE_D + 0.9              # 27.9 bore
RIB_D = POLE_D - 0.3               # 8 crush ribs -> 26.7 ID press fit
COLLAR_OD = 44.0
COLLAR_X = OUT_W / 2 + COLLAR_OD / 2 - 3.0   # collar on +X side wall
BORE_DEPTH = 48.0                  # rod engagement
COLLAR_H = 64.0

# DHT11 pod
POD_W, POD_D, POD_H, POD_WALL = 56.0, 36.0, 50.0, 3.0
POD_BOSSES = [(-21.5, -90.0), (21.5, -90.0), (-21.5, -116.0), (21.5, -116.0)]   # fused 1 mm into pod walls

# probes (MEASURE YOUR PROBES and edit)
TURB_D = 32.5
TDS_D = 12.8


def rbox(w, l, h, r, z0=0.0):
    return (cq.Workplane("XY").box(w, l, h, centered=(True, True, False))
            .edges("|Z").fillet(r).translate((0, 0, z0)))


def screw_points():
    hx = IN_W / 2 + LID_SCREW_OFF
    hy = IN_L / 2 + LID_SCREW_OFF
    pts = [(sx * hx, y) for sx in (-1, 1) for y in (-58.0, 0.0, 58.0)]
    pts += [(0, hy), (0, -hy)]
    return pts


# ============================ BODY ============================
def make_body():
    body = rbox(OUT_W, OUT_L, BODY_H, BODY_R).edges("<Z").chamfer(5)

    # top flange with 45deg underside (prints support-free, acts as drip edge)
    flange = rbox(FL_W, FL_L, FLANGE_H, FL_R, BODY_H - FLANGE_H).faces("<Z").edges().chamfer(FLANGE_OUT - 0.01)
    body = body.union(flange)

    # "waterline" accent band wrapping the body
    ring = rbox(OUT_W + 4, OUT_L + 4, 2.4, BODY_R + 2, 9.0).cut(rbox(OUT_W - 2.2, OUT_L - 2.2, 2.4, BODY_R - 1.1, 9.0))
    body = body.cut(ring)

    # DHT11 radiation-shield pod on -Y end
    pod_y0 = -OUT_L / 2 + 1.0
    pod_y1 = -OUT_L / 2 - POD_D
    pod = (cq.Workplane("XY").box(POD_W, pod_y0 - pod_y1, POD_H, centered=(True, True, False))
           .translate((0, (pod_y0 + pod_y1) / 2, 0)))
    pod = pod.edges("|Z").edges("<Y").fillet(12)
    pod = pod.faces(">Z").edges("not >Y").fillet(7)
    pod = pod.faces("<Z").edges("not >Y").chamfer(2)
    body = body.union(pod)

    # ---- integrated pole collar (+X side), prints standing on the bed ----
    cx = COLLAR_X
    collar = cq.Workplane("XY").circle(COLLAR_OD / 2).extrude(COLLAR_H).translate((cx, 0, 0))
    collar = collar.faces(">Z").edges().chamfer(9).faces("<Z").edges().chamfer(1.5)
    web = cq.Workplane("XY").box(cx - OUT_W / 2 + 4, 34, COLLAR_H - 12, centered=(False, True, False)).translate((OUT_W / 2 - 4, 0, 0))
    web = web.edges("|Z").edges(">X").fillet(3).faces(">Z").edges(">X").chamfer(8)
    body = body.union(collar).union(web)
    # fin gussets top & bottom of web for a stiff, stylish spine
    for sy in (-1, 1):
        fin = (cq.Workplane("XZ").polyline([(OUT_W / 2 - 2, 8), (OUT_W / 2 - 2, 52), (cx, 8)]).close()
               .extrude(1.5, both=True).translate((0, sy * 19.5, 0)))
        body = body.union(fin)
    # M5 lock bosses (captive nut, slot opens upward = support-free)
    for z in (16.0, 40.0):
        boss = cq.Workplane("XY").box(14, 16, 18).translate((cx + COLLAR_OD / 2 + 2, 0, z))
        body = body.union(boss)
    
    body = body.cut(rbox(IN_W, IN_L, BODY_H, IN_R, FLOOR))

    # bore with 45deg conical roof (rod self-centres, no bridging) + crush ribs
    bore = cq.Workplane("XY").circle(BORE_D / 2).extrude(BORE_DEPTH).translate((cx, 0, -1))
    cone = (cq.Workplane("XY").circle(BORE_D / 2).workplane(offset=BORE_D / 2).circle(0.3).loft()
            .translate((cx, 0, BORE_DEPTH - 1)))
    lead = (cq.Workplane("XY").circle(BORE_D / 2 + 1.5).workplane(offset=2.5).circle(BORE_D / 2).loft()
            .translate((cx, 0, -0.01)))
    body = body.cut(bore).cut(cone).cut(lead)
    for i in range(8):
        a = i * 45 + 22.5
        rib = (cq.Workplane("XY").box(BORE_D / 2 - RIB_D / 2 + 0.4, 1.6, BORE_DEPTH - 10, centered=(False, True, False))
               .translate((RIB_D / 2, 0, 6)).rotate((0, 0, 0), (0, 0, 1), a).translate((cx, 0, 0)))
        body = body.union(rib)
    # M5 thumb-screw holes + nut slots
    for z in (16.0, 40.0):
        body = body.cut(cq.Workplane("YZ").circle(M5_CLEAR / 2).extrude(30).translate((cx + 8, 0, z)))
        body = body.cut(cq.Workplane("XY").box(4.4, 8.6, 20, centered=(True, True, False))
                        .translate((cx + COLLAR_OD / 2 + 1.5, 0, z - 4.7)))
    # optional through-pin (drill rod 5.5 mm) for a no-rotate, no-pull-off joint
    body = body.cut(cq.Workplane("XZ").circle(M5_CLEAR / 2).extrude(40, both=True).translate((cx, 0, 28)))
    # hex nut recess on -Y face, washer counterbore on +Y face
    hexr = (cq.Workplane("XY").polygon(6, 9.4).extrude(5).rotate((0, 0, 0), (1, 0, 0), -90)
            .translate((cx, -COLLAR_OD / 2 - 1, 28)))
    cb = (cq.Workplane("XY").circle(5.2).extrude(5).rotate((0, 0, 0), (1, 0, 0), 90)
          .translate((cx, COLLAR_OD / 2 + 1, 28)))
    body = body.cut(hexr).cut(cb)

    # pod interior with 45deg hip roof (no supports)
    pin_y1 = pod_y1 + POD_WALL
    pin_y0 = -OUT_L / 2
    # OPEN BOTTOM: sensor goes in from underneath, air rises through it (like a Stevenson screen)
    ROOF = 10.0
    in_h = POD_H - POD_WALL - ROOF + 1
    pin = (cq.Workplane("XY").box(POD_W - 2 * POD_WALL, pin_y0 - pin_y1, in_h, centered=(True, True, False))
           .translate((0, (pin_y0 + pin_y1) / 2, -1)))
    pin = pin.edges("|Z").edges("<Y").fillet(12 - POD_WALL)       # follows the outer R12 corners
    w1 = pin.faces(">Z").wires().val()
    w2 = w1.offset2D(-ROOF, "intersection")[0].translate(cq.Vector(0, 0, ROOF))
    roof = cq.Workplane("XY").add(cq.Solid.makeLoft([w1, w2]))
    pin = pin.union(roof)
    body = body.cut(pin)
    pod_cy = (pin_y0 + pin_y1) / 2

    # angled louvers (outside opening lower than inside -> sheds rain/spray)
    for z in range(12, 31, 6):
        # -Y face
        s = (cq.Workplane("XY").box(POD_W - 30, 12, 2.4).rotate((0, 0, 0), (1, 0, 0), 45)
             .translate((0, pod_y1 + POD_WALL / 2, z)))
        body = body.cut(s)
        for sx in (-1, 1):
            s = (cq.Workplane("XY").box(12, 14, 2.4)
                 .rotate((0, 0, 0), (0, 1, 0), 45 * sx)
                 .translate((sx * (POD_W / 2 - POD_WALL / 2), pod_cy + 3, z)))
            body = body.cut(s)

    # wire pass-through pod -> main cavity, Ø10 (Dupont plug fits; seal with silicone after wiring)
    body = body.cut(cq.Workplane("XY").circle(5.0).extrude(14).rotate((0, 0, 0), (1, 0, 0), -90)
                    .translate((17, -OUT_L / 2 - 6, 28)))

    # DHT11 slide-in holder on the body wall: U-channel open at the bottom.
    # Fits bare DHT11 (15.5 wide) or the 3-pin module board (<=16 wide); grille faces the louvers.
    wall_y = -OUT_L / 2
    CH_W, CH_D, CH_TOP = 16.6, 9.0, 33.0
    ch = (cq.Workplane("XY").box(CH_W + 4.4, CH_D + 2.2, CH_TOP + 4, centered=(True, False, False))
          .translate((0, wall_y - CH_D - 2.2, 0)))
    ch = ch.faces(">Z").edges("<Y").chamfer(3)
    ch = ch.cut(cq.Workplane("XY").box(CH_W, CH_D + 0.5, CH_TOP + 1, centered=(True, False, False))
                .translate((0, wall_y - CH_D, -1)))
    ch = ch.cut(cq.Workplane("XY").box(11.0, 4, CH_TOP + 1, centered=(True, False, False))
                .translate((0, wall_y - CH_D - 3, -1)))
    # lead-in chamfer at the mouth
    ch = ch.cut(cq.Workplane("XY").rect(CH_W + 3, CH_D + 1.5).workplane(offset=1.5).rect(CH_W, CH_D).loft()
                .translate((0, wall_y - CH_D / 2 + 0.25, -0.01)))
    body = body.union(ch)

    # 4 bosses for the screw-on DHT base plate (M3 heat-set inserts from below)
    for (x, y) in POD_BOSSES:
        body = body.union(cq.Workplane("XY").circle(4.5).extrude(8).translate((x, y, 0)))
        body = body.cut(cq.Workplane("XY").circle(INSERT_M3_D / 2).extrude(6.5).translate((x, y, -0.01)))

    # PCB standoffs (heat-set M3 inserts)
    hx, hy = PCB_W / 2 - PCB_HOLE_INSET, PCB_L / 2 - PCB_HOLE_INSET
    for sx in (-1, 1):
        for sy in (-1, 1):
            so = cq.Workplane("XY").circle(4.5).extrude(STANDOFF_H).translate((sx * hx, sy * hy, FLOOR - 0.5))
            gus = (cq.Workplane("XY").circle(6.5).workplane(offset=4).circle(4.5).loft()
                   .translate((sx * hx, sy * hy, FLOOR - 0.5)))
            body = body.union(so).union(gus)
            body = body.cut(cq.Workplane("XY").circle(INSERT_M3_D / 2).extrude(8)
                            .translate((sx * hx, sy * hy, FLOOR + STANDOFF_H - 8)))

    # cable gland holes (bottom exit = no water tracking into box)
    for x in GLAND_X:
        body = body.cut(cq.Workplane("XY").circle(GLAND_D / 2).extrude(FLOOR + 2).translate((x, GLAND_Y, -1)))

    # lid: gasket groove + M3 insert holes
    g_out = rbox(IN_W + 2 * (GASKET_OFF + GASKET_W / 2), IN_L + 2 * (GASKET_OFF + GASKET_W / 2), GASKET_D + 1,
                 IN_R + GASKET_OFF + GASKET_W / 2, BODY_H - GASKET_D)
    g_in = rbox(IN_W + 2 * (GASKET_OFF - GASKET_W / 2), IN_L + 2 * (GASKET_OFF - GASKET_W / 2), GASKET_D + 1,
                IN_R + GASKET_OFF - GASKET_W / 2, BODY_H - GASKET_D)
    body = body.cut(g_out.cut(g_in))
    for (x, y) in screw_points():
        body = body.cut(cq.Workplane("XY").circle(INSERT_M3_D / 2).extrude(INSERT_M3_DEPTH + 1)
                        .translate((x, y, BODY_H - INSERT_M3_DEPTH)))

    # -X face: name plate + coastal wave motif (debossed, prints clean on a vertical wall)
    PL = cq.Plane(origin=(-OUT_W / 2, 0, 0), xDir=(0, -1, 0), normal=(-1, 0, 0))
    body = body.cut(cq.Workplane(PL).center(0, 44).text("TIDEWATCH", 13, -1.0, combine=False,
                                                         halign="center", valign="center", kind="bold"))
    body = body.cut(cq.Workplane(PL).center(0, 34).text("COASTAL  &  MANGROVE  MONITOR", 4.6, -0.7, combine=False,
                                                         halign="center", valign="center"))
    for k, (zc, ph, amp) in enumerate(((25.0, 0.0, 2.0), (20.0, 1.2, 2.4), (15.0, 2.4, 2.8))):
        up, lo = [], []
        for i in range(0, 121):
            y = -60 + i
            z = zc + amp * math.sin(2 * math.pi * y / 40.0 + ph) * (1 - (abs(y) / 60) ** 4)
            up.append((y, z + 0.8)); lo.append((y, z - 0.8))
        wave = cq.Workplane(PL).polyline(up + lo[::-1]).close().extrude(-0.9, combine=False)
        body = body.cut(wave)
    return body


# ============================ LID PARTS ============================
def lid_outline_sketch():
    return cq.Sketch().rect(FL_W, FL_L).vertices().fillet(FL_R)


def make_acrylic():
    a = rbox(FL_W, FL_L, ACRYLIC_T, FL_R)
    for (x, y) in screw_points():
        a = a.cut(cq.Workplane("XY").circle(M3_CLEAR / 2).extrude(ACRYLIC_T + 2).translate((x, y, -1)))
    return a


def make_bezel():
    b = rbox(FL_W, FL_L, BEZEL_T, FL_R).faces(">Z").edges().chamfer(1.2)
    b = b.cut(rbox(BEZEL_OPEN_W, BEZEL_OPEN_L, BEZEL_T + 2, BEZEL_OPEN_R, -1))
    for (x, y) in screw_points():
        b = b.cut(cq.Workplane("XY").circle(M3_CLEAR / 2).extrude(BEZEL_T + 2).translate((x, y, -1)))
        b = b.cut(cq.Workplane("XY").circle(3.3).extrude(2).translate((x, y, BEZEL_T - 1.4)))
    return b


# ============================ DHT BASE PLATE ============================
def make_dht_plate():
    """Screw-on louvered floor for the DHT11 pod. Print flat, top face down not needed."""
    T = 3.0
    y_in, y_out = -OUT_L / 2, -OUT_L / 2 - POD_D
    p = (cq.Workplane("XY").box(POD_W, y_in - y_out, T, centered=(True, True, False))
         .translate((0, (y_in + y_out) / 2, 0)))
    p = p.edges("|Z").edges("<Y").fillet(12)
    p = p.faces("<Z").edges("not >Y").chamfer(1.2)
    # vent slots (air rises through the sensor chamber)
    for y in (-101.0, -106.5, -112.0):
        p = p.cut(cq.Workplane("XY").slot2D(26, 3.2).extrude(T + 2).translate((0, y, -1)))
    for sx in (-1, 1):
        p = p.cut(cq.Workplane("XY").slot2D(10, 3.2, 90).extrude(T + 2).translate((sx * 20.5, -103, -1)))
    # countersunk M3 holes
    for (x, y) in POD_BOSSES:
        p = p.cut(cq.Workplane("XY").circle(M3_CLEAR / 2).extrude(T + 2).translate((x, y, -1)))
        p = p.cut(cq.Workplane("XY").circle(3.4).workplane(offset=1.8).circle(1.6).loft().translate((x, y, -0.01)))
    # small locating lip that keys into the pod opening
    lip = rbox(POD_W - 2 * POD_WALL - 0.6, POD_D - POD_WALL - 0.6, 2.0, 2, T)
    lip = lip.translate((0, (y_in + y_out) / 2 + (POD_WALL) / 2 - 0.3 + 0.3, 0))
    lip = lip.cut(rbox(POD_W - 2 * POD_WALL - 4.6, POD_D - POD_WALL - 4.6, 3, 1, T - 0.5)
                  .translate((0, (y_in + y_out) / 2 + POD_WALL / 2, 0)))
    for (x, y) in POD_BOSSES:
        lip = lip.cut(cq.Workplane("XY").circle(5.0).extrude(5).translate((x, y, T - 1)))
    lip = lip.cut(cq.Workplane("XY").box(CH_W_PLATE, 14, 5, centered=(True, False, False)).translate((0, -OUT_L / 2 - 14, T - 1)))
    return p.union(lip)


CH_W_PLATE = 22.0


# ============================ POLE MOUNT ============================
def make_pole_mount():
    PL = 6.0
    TUBE_L = 60.0
    OD = POLE_D + POLE_CLR + 12.0
    plate = rbox(2 * MOUNT_BOLT + 22, 2 * MOUNT_BOLT + 22, PL, 9).faces(">Z").edges().chamfer(1)
    tube = cq.Workplane("XY").circle(OD / 2).extrude(TUBE_L).translate((0, 0, PL - 0.5))
    tube = tube.faces(">Z").edges().chamfer(1.5)
    m = plate.union(tube)
    # 4 gussets on the axes (bolts sit on diagonals)
    for ang in (0, 90, 180, 270):
        g = (cq.Workplane("XZ").polyline([(OD / 2 - 1, PL), (MOUNT_BOLT + 10, PL), (OD / 2 - 1, PL + 30)]).close()
             .extrude(2, both=True).rotate((0, 0, 0), (0, 0, 1), ang))
        m = m.union(g)
    # bore (rod butts against 3 mm cap under the box)
    m = m.cut(cq.Workplane("XY").circle((POLE_D + POLE_CLR) / 2).extrude(TUBE_L + 5).translate((0, 0, 3)))
    m = m.cut(cq.Workplane("XY").circle((POLE_D + POLE_CLR) / 2 + 0.8).workplane(offset=2)
              .circle((POLE_D + POLE_CLR) / 2).loft().translate((0, 0, PL + TUBE_L - 2.5)))
    # bolt holes with counterbore on the tube side
    for sx in (-1, 1):
        for sy in (-1, 1):
            m = m.cut(cq.Workplane("XY").circle(M4_CLEAR / 2).extrude(PL + 2).translate((sx * MOUNT_BOLT, sy * MOUNT_BOLT, -1)))
            m = m.cut(cq.Workplane("XY").circle(4.3).extrude(10).translate((sx * MOUNT_BOLT, sy * MOUNT_BOLT, PL - 3)))
    # two M5 thumb-screw locks with captive-nut bosses (45deg / 225deg, different heights)
    for ang, z in ((45, PL + 22), (225, PL + 46)):
        boss = (cq.Workplane("XY").box(12, 16, 16).translate((OD / 2 + 3, 0, z)))
        hole = cq.Workplane("YZ").circle(M5_CLEAR / 2).extrude(30).translate((POLE_D / 2 - 2, 0, z))
        nut = cq.Workplane("XY").box(4.4, 8.4, 20, centered=(True, True, False)).translate((OD / 2 + 2.5, 0, z - 5))
        boss = boss.cut(hole).cut(nut)
        boss = boss.rotate((0, 0, 0), (0, 0, 1), ang)
        m = m.union(boss)
        m = m.cut(hole.rotate((0, 0, 0), (0, 0, 1), ang))
        m = m.cut(nut.rotate((0, 0, 0), (0, 0, 1), ang))
    # drain-weep slot so rain inside the pipe can't pool against the box
    return m


# ============================ PROBE ARM ============================
def make_probe_arm():
    """One-piece pinch clamp: slit ring + bolt ears, arm and probe plate."""
    H = 24.0
    RI = (POLE_D + 0.6) / 2
    RO = RI + 7
    ring = cq.Workplane("XY").circle(RO).extrude(H)
    ears = cq.Workplane("XY").box(16, 20, H, centered=(True, True, False)).translate((-RO - 5, 0, 0))
    ears = ears.edges("|Z").edges("<X").fillet(4)
    c = ring.union(ears)
    arm_t = 12.0
    plate_cx = RO + 72
    c = c.union(rbox(70, 22, arm_t, 4).translate((RO + 30, 0, 0)))
    c = c.union(rbox(52, 70, arm_t, 10).translate((plate_cx, 0, 0)))
    c = c.union(cq.Workplane("XY").circle(TURB_D / 2 + 4).extrude(H).translate((plate_cx, -14, 0)))
    c = c.union(cq.Workplane("XY").circle(TDS_D / 2 + 4).extrude(H).translate((plate_cx, 22, 0)))
    for sy in (-1, 1):
        c = c.union(cq.Workplane("XZ").polyline([(RO - 2, arm_t), (RO + 22, arm_t), (RO - 2, H)]).close()
                    .extrude(1.5, both=True).translate((0, sy * 8, 0)))
    c = c.cut(cq.Workplane("XY").circle(RI).extrude(H + 2).translate((0, 0, -1)))
    # slit + clamp bolt (M4, nut trap)
    c = c.cut(cq.Workplane("XY").box(RO + 20, 1.6, H + 2, centered=(False, True, False)).translate((-RO - 18, 0, -1)))
    bolt = cq.Workplane("XY").circle(M4_CLEAR / 2).extrude(40).rotate((0, 0, 0), (1, 0, 0), 90).translate((-RO - 6, 20, H / 2))
    nut = (cq.Workplane("XY").polygon(6, 8.1 / math.cos(math.pi / 6)).extrude(5).rotate((0, 0, 0), (1, 0, 0), -90)
           .translate((-RO - 6, -10.5, H / 2)))
    c = c.cut(bolt).cut(nut)
    c = c.cut(cq.Workplane("XY").circle(TURB_D / 2).extrude(H + 2).translate((plate_cx, -14, -1)))
    c = c.cut(cq.Workplane("XY").circle(TDS_D / 2).extrude(H + 2).translate((plate_cx, 22, -1)))
    for cy in (-14, 22):
        c = c.cut(cq.Workplane("YZ").circle(1.35).extrude(30).translate((plate_cx, cy, 18)))
    return c


# ============================ CABLE CLIP ============================
def make_cable_clip():
    H = 10.0
    ri = POLE_D / 2 + 0.2
    ro = ri + 3.0
    c = cq.Workplane("XY").circle(ro).circle(ri).extrude(H)
    c = c.cut(cq.Workplane("XY").box(30, 21, H + 2, centered=(False, True, False)).translate((ri * 0.55, 0, -1)))
    cr = 5.5
    cc = cq.Workplane("XY").circle(cr + 2.4).circle(cr).extrude(H).translate((-(ro + cr), 0, 0))
    cc = cc.cut(cq.Workplane("XY").box(10, 7, H + 2, centered=(False, True, False)).translate((-(ro + 2 * cr + 3), 0, -1)))
    c = c.union(cc)
    return c


if __name__ == "__main__":
    import glob
    for f in glob.glob(os.path.join(OUT, "*")):
        os.remove(f)
    parts = {}
    parts["01_body_with_pole_collar"] = make_body()
    parts["02_bezel"] = make_bezel()
    parts["03_acrylic_lid_5mm"] = make_acrylic()
    parts["04_probe_arm"] = make_probe_arm()
    parts["06_dht_base_plate"] = make_dht_plate()
    parts["05_cable_clip_x4"] = make_cable_clip()
    for n, p in parts.items():
        cq.exporters.export(p, os.path.join(OUT, n + ".stl"), tolerance=0.05, angularTolerance=0.15)
        cq.exporters.export(p, os.path.join(OUT, n + ".step"))
        bb = p.val().BoundingBox()
        print(f"{n:28s} {bb.xlen:7.1f} x {bb.ylen:7.1f} x {bb.zlen:6.1f}  x[{bb.xmin:.1f},{bb.xmax:.1f}] y[{bb.ymin:.1f},{bb.ymax:.1f}] valid={p.val().isValid()} solids={len(p.solids().vals())}")
    cq.exporters.export(parts["03_acrylic_lid_5mm"].section(ACRYLIC_T / 2),
                        os.path.join(OUT, "03_acrylic_lid_5mm_LASER.dxf"))
