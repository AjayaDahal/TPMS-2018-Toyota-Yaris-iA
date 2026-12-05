/**
 * Hardware facts for the viewer's texts, read from the generated reports so they cannot go stale:
 *   01-hardware/enclosure/enclosure_report.json   (make_enclosure.py)
 *   01-hardware/enclosure/mounts_report.json      (make_mounts.py)
 * The scenes build their part descriptions from these fields and from the phrases below. A report that lacks a
 * field stops the viewer with the field's name and the command that writes it (checkReports).
 */

export const ENC_DIR = "../../01-hardware/enclosure/";

const ENC_FIELDS = [
  "display", "mount", "ports_face", "proud_of_trim_mm", "overall_mm.depth", "box_mm.clear_pocket_depth_needed",
  "box_mm.behind_lid", "box_mm.behind_plate", "z_levels_mm.lip_front", "z_levels_mm.plate_back",
  "z_levels_mm.pi_bottom", "z_levels_mm.pi_tall", "z_levels_mm.pcb_bottom", "z_levels_mm.pcb_top",
  "z_levels_mm.lid_inner", "display_mount.cable_slot", "front_view_mm.active", "front_view_mm.bezel",
  "front_view_mm.box", "usb_passthrough.count", "usb_passthrough.socket_reach_right_of_bezel_mm",
  "usb_passthrough.wing_front_proud_of_bezel_mm", "pcb_bay_mm.fan.under_fan", "pcb_constraints.fan_zone",
  "pcb_constraints.fan_screws", "pcb_constraints.pins_below_mm", "test_prints.ts7_gauge.volume_cm3",
  "front_view_mm.usb_wing", "front_view_mm.buzzer", "viewer_frame.pcb_center_mm", "console_opening_mm.height",
  "pcb_constraints.outline", "pcb_constraints.sma_strip", "pcb_constraints.max_part_height_mm",
  "hardware.display_to_bezel", "hardware.bezel_to_plate", "hardware.pi_to_posts", "hardware.lid_to_box",
  "hardware.pcb_to_posts", "hardware.inserts", "hardware.fan", "hardware.amps", "hardware.antenna",
  "hardware.piezo", "hardware.usb_wing", "hardware.usb_passthrough", "buzzer.part", "buzzer.where",
  "buzzer.fires_through", "buzzer.wiring", "buzzer.behaviour", "usb_passthrough.hole", "usb_passthrough.faces",
  "usb_passthrough.wing_mm", "usb_passthrough.cable", "raspberry_pi.jack_clearance_mm", "raspberry_pi.fitting",
  "raspberry_pi.hdmi_port", "raspberry_pi.sd_slot_mm", "raspberry_pi.sd_card", "pcb_bay_mm.fan.centre",
  "pcb_bay_mm.fan.size", "pcb_bay_mm.antenna.zone", "pcb_bay_mm.antenna.notch", "openings_into_box",
  "printing.printer", "printing.material", "printing.brim_mm", "printing.supports", "printing.shrink",
  "printing.order", "test_prints.ts7_gauge.size_mm", "test_prints.ts7_gauge.use", "parameters.BED",
  "parameters.MOD_W", "parameters.MOD_H", "parameters.LIP_COVER", "parameters.LIP_GAP", "parameters.SLOT_W",
  "parameters.BEZEL_TB", "parameters.BACK_CLR", "parameters.AIR_GAP", "parameters.FAN_ZONE_H",
  "parameters.ANT_UNDER", "parameters.PCB_W", "parameters.PCB_T", "parameters.PI_BOARD_T", "parameters.PI_TOP_H",
  "parameters.FAN", "parameters.FAN_T", "volumes_cm3", "files.print_ts7_gauge.file", "checks",
];
const MOUNT_FIELDS = [
  "camera_pod.aim_deg.outward_of_straight_back", "camera_pod.aim_deg.down", "camera_pod.fov_deg.horizontal",
  "camera_pod.size_mm", "camera_pod.below_cap_mm", "camera_pod.cap_holes.cable", "camera_pod.cap_holes.screws",
  "camera_pod.cap_holes.screw", "camera_pod.cap_holes.guide", "camera_pod.set_screw", "camera_pod.inserts",
  "camera_pod.camera.body_d", "led_pods.left.at_m", "led_pods.right.at_m", "led_pods.left.tilt_from_sail_deg",
  "parameters.LED_RECESS", "parameters.LED_D", "parameters.BED", "parameters.BRIM", "parameters.VHB_T",
  "parameters.PLUG_PASS_D", "volumes_cm3", "files", "checks",
];

function missing(obj, paths) {
  return paths.filter((path) => path.split(".").reduce((o, k) => (o == null ? undefined : o[k]), obj) === undefined);
}

/** Throws with the missing fields and the command that regenerates the report. */
export function checkReports(enc, mr) {
  for (const [obj, fields, file, script] of [[enc, ENC_FIELDS, "enclosure_report.json", "make_enclosure.py"],
    [mr, MOUNT_FIELDS, "mounts_report.json", "make_mounts.py"]]) {
    const gone = missing(obj, fields);
    if (gone.length) {
      throw new Error(`01-hardware/enclosure/${file} has no ${gone.map((g) => `"${g}"`).join(", ")}: the viewer's part ` +
        `texts are built from it. Run python3 01-hardware/enclosure/${script}, then reload.`);
    }
  }
}

export const cap = (s) => s.charAt(0).toUpperCase() + s.slice(1);
const by = (a) => a.join(" × ");

/** Phrases and numbers shared by the scenes and the inspector tabs. */
export function hardwareFacts(enc, mr) {
  checkReports(enc, mr);
  const o = enc.overall_mm, b = enc.box_mm, pi = enc.raspberry_pi, P = enc.parameters, pr = enc.printing;
  const bay = enc.pcb_bay_mm, gauge = enc.test_prints.ts7_gauge;
  const opening = (what) => {
    const e = enc.openings_into_box.find((q) => q.what === what);
    if (!e) throw new Error(`01-hardware/enclosure/enclosure_report.json lists no "${what}" in openings_into_box. Run python3 01-hardware/enclosure/make_enclosure.py, then reload.`);
    return [...e.mm].sort((p, q) => q - p);
  };
  const gate = (r) => ({ passed: r.checks.filter((c) => c.ok).length, total: r.checks.length, ok: r.checks.every((c) => c.ok) });
  const jacks = `the Pi's USB 2, USB 3 and Ethernet jacks pass through the box wall in three fitted openings, each ` +
    `${pi.jack_clearance_mm} mm larger than its jack (placed from Raspberry Pi's drawing)`;
  const leadSlot = `${by(opening("display-lead slot"))} mm display-lead slot above the USB jacks`;
  const sdSlot = `${by(pi.sd_slot_mm)} mm micro-SD slot in the opposite wall`;
  const antNotch = `${bay.antenna.notch[0]} mm notch in that wall's rim, where the antenna lead leaves (a tongue on the lid closes it)`;
  const fanZone = P.FAN + 2;                       // as make_enclosure.py: the fan's square + 1 mm all round
  return {
    overall: `${o.width} × ${o.height} × ${o.depth} mm`,
    box: `${b.width} × ${b.height} mm, ${b.behind_plate} mm deep behind the plate`,
    pocket: `≥ ${b.clear_pocket_depth_needed} mm of clear depth, ${b.behind_lid} mm of it behind the lid for the harness and the fan's air`,
    board: `${P.MOD_W} × ${P.MOD_H} mm`,
    pcb: `${P.PCB_W} × ${P.PCB_W} × ${P.PCB_T} mm`,
    jacks, leadSlot, sdSlot, antNotch,
    openings: `${jacks}; a ${leadSlot}; a ${sdSlot}; a ${antNotch}`,
    bed: `${P.BED[0]} × ${P.BED[1]} mm`,
    bedMm: [P.BED[0], P.BED[1]],
    printRules: `${cap(pr.material)}. Checked on the ${pr.printer} with a ${pr.brim_mm} mm brim (the pods and the ` +
      `drill guide: ${mr.parameters.BRIM} mm); supports: ${pr.supports}`,
    gauge: {
      file: enc.files.print_ts7_gauge.file,
      size: `${by(gauge.size_mm)} mm`,
      volume: gauge.volume_cm3,
      first: `Print this FIRST: ${pr.order[0]}. ${cap(gauge.use)}. ${cap(pr.shrink)}`,
    },
    // PCB keep-outs in template mm (x, y from the board's top-left, parts side up): [x, y, w, h] and the height
    // parts may reach inside them
    keepouts: {
      fan: { zone: [bay.fan.centre[0] - fanZone / 2, bay.fan.centre[1] - fanZone / 2, fanZone, fanZone], height: P.FAN_ZONE_H },
      antenna: { zones: bay.antenna.zone.map(([x0, y0, x1, y1]) => [x0, y0, +(x1 - x0).toFixed(2), +(y1 - y0).toFixed(2)]), height: P.ANT_UNDER },
    },
    gates: { enclosure: gate(enc), mounts: gate(mr) },
  };
}
