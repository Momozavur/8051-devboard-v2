#!/usr/bin/env python3
"""Generate the 8051 Development Board V2 schematic."""

import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import ksch                                                   # noqa: E402
from sexp import Sym, dump                                    # noqa: E402
from common import PROJECT, ROOT_DIR, REV, DATE, GREY, box, note  # noqa: E402

KICAD_CLI = "/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"

SHEETS = [
    # module,     file,                  title,                          page
    ("power",     "power.kicad_sch",     "Power Inlets: PD and Jack",      "2"),
    ("rails",     "rails.kicad_sch",     "5V/3A Buck and Logic Rails",     "3"),
    ("usbprog",   "usbprog.kicad_sch",   "USB-C Programmer and Console",   "4"),
    ("mcu",       "mcu.kicad_sch",       "MCU Core",                       "5"),
    ("bus",       "bus.kicad_sch",       "Port Bus Selectors",             "6"),
    ("patch",     "patch.kicad_sch",     "Signal Patch Matrix",            "7"),
    ("display",   "display.kicad_sch",   "Displays",                       "8"),
    ("userio",    "userio.kicad_sch",    "LEDs, Switches, Buzzer",         "9"),
    ("keypad",    "keypad.kicad_sch",    "4x4 Keypad",                    "10"),
    ("analog",    "analog.kicad_sch",    "Analog / ADC",                  "11"),
    ("dac",       "dac.kicad_sch",       "Analog Out and Sensors",        "12"),
    ("sensors",   "sensors.kicad_sch",   "I2C Sensors",                   "13"),
    ("actuators", "actuators.kicad_sch", "Relays, H-Bridge, Servos",      "14"),
    ("extio",     "extio.kicad_sch",     "External I/O",                  "15"),
]

ROOT_UUID = ksch.uid("rootsheet")


def root_sheet(lib):
    sh = ksch.Sheet(lib, "root", paper="A3",
                    title="8051 Development Board V2", rev=REV, date=DATE,
                    comments={1: "Modular 8051 mechatronics trainer",
                              2: "AT89S52 - USB-C PD power, USB-C programming, "
                                 "shunt-jumper interconnect"})
    sh.uuid = ROOT_UUID
    sh._project = PROJECT
    sh._path = "/" + ROOT_UUID

    sh.text("8051 DEVELOPMENT BOARD  V2", (20.32, 24.13), size=5.0, bold=True,
            color=(40, 40, 40, 1.0))
    sh.text("A modular 8051 trainer for assembly programming and mechatronics\n"
            "AT89S52 @ 11.0592 MHz  -  USB-C PD power, USB-C programming, "
            "every connection made with a 0.1 in shorting jumper",
            (20.32, 31.75), size=2.0, color=(80, 80, 80, 1.0))

    blurbs = {
        "power":     "USB-C PD sink negotiates 9-15 V\nfrom a charger; barrel jack as the\nalternative.  One jumper picks the\nsource.  CYPD3177, no firmware.",
        "rails":     "TPS54340 buck: 9-24 V in, 5 V at\n3 A out for the actuators.  A second\njumper picks whether logic runs from\nthat or from the USB port.  3V3 LDO.",
        "usbprog":   "ATmega32U4 bridges one USB-C to\nboth the AT89S52 ISP port and the\nUART console.  2x3 ISP header in\nparallel for an external USBasp.",
        "mcu":       "AT89S52 in a DIP-40 socket.\nReset, 11.0592 MHz clock, EA high,\nPort 0 pull-ups.  All four ports on\n1x8 headers and on global labels.",
        "bus":       "Five 8-bit blocks, two 8-bit buses.\nShunt a bit up for P0, down for P2,\nor leave it open and patch it.\nThis is where the board is wired.",
        "patch":     "One jumper per signal: P1 services,\nactuator drive, aux sink, display\ncontrol, and 1-of-N selectors for\nthe two interrupts and two timers.",
        "display":   "16x2 HD44780 LCD with contrast and\nbacklight control.  4-digit common\nanode 7-segment, multiplexed:\nTBD62083 sinks, BC807s source.",
        "userio":    "8 active-low LEDs, 8-way DIP switch\nwith pull-ups, piezo buzzer with a\ntransistor driver, INT0/INT1\nbuttons, debounced.",
        "keypad":    "4x4 matrix of tactile switches.\nRow pull-ups and column series\nresistors so a double key press\ncannot short two port pins.",
        "analog":    "MCP3208 12-bit 8-channel SPI ADC\non the 5 V rail, with a 10k panel\npot on CH0 and CH1-CH7 selected\nby jumper on the patch sheet.",
        "dac":       "MCP4922 dual 12-bit DAC behind two\nunity-gain buffers, plus the two\nanalogue sensors: a 10k NTC and a\nphototransistor.",
        "sensors":   "One I2C bus, level shifted 5V/3V3:\nLM75B temperature, DS3231M RTC with\na CR2032, LSM6DSO 6-axis IMU, and\nan expansion header.",
        "actuators": "Two SPDT relays on a DMOS driver,\na DRV8833 dual H-bridge, four servo\nports.  Each branch separately\nfused off the 5 V / 3 A rail.",
        "extio":     "TSOP38238 IR receiver, two\nquadrature encoder ports with\nfiltering, an HC-SR04 rangefinder\nport, and a general sensor port.",
    }
    for i, (mod, fn, title, page) in enumerate(SHEETS):
        x = 20.32 + (i % 4) * 100.33
        y = 46.99 + (i // 4) * 43.18
        sh.sheet_symbol(title, fn, (x, y), (74.93, 29.21), page=page)
        sh.text(blurbs[mod], (x + 2.54, y + 8.89), size=1.6, color=GREY)

    sh.text(
        "HOW THIS BOARD IS MEANT TO BE USED\n"
        "\n"
        "Nothing is hard wired to a port pin.  Every peripheral terminates in a named signal, every\n"
        "signal appears on a jumper header opposite a port pin, and the connection is a 0.1 in shunt -\n"
        "the same part that sets a jumper on a PC motherboard.  Put a shunt on and the link exists;\n"
        "pull it and the port pin is free and the signal is on an exposed pin for a patch wire.\n"
        "\n"
        "An AT89S52 has 32 I/O pins and this board has about sixty signals that want one.  That is not\n"
        "an oversight.  Choosing which twenty of them to connect for today's lab is the exercise, and\n"
        "the board makes that choice visible: you can read what it is wired to do by looking at it.\n"
        "\n"
        "The only permanent connections are the ones programming needs - P1.5/P1.6/P1.7 and RST to\n"
        "the on-board programmer - and even those have an isolation jumper.",
        (20.32, 228.60), size=1.8, color=(70, 70, 70, 1.0))

    sh.text(
        "POWER, IN ONE PARAGRAPH\n"
        "\n"
        "Plug a USB-C phone charger into J4 and the\n"
        "board asks it for 9-15 V at 2 A, bucks that to\n"
        "5 V at 3 A, and runs the motors, servos and\n"
        "relays from it.  Plug a laptop into J7 and the\n"
        "logic and the programmer run from 500 mA of\n"
        "USB while the actuator rail stays dead - which\n"
        "is the correct behaviour, not a fault.  Plug in\n"
        "both and you can program the board with one\n"
        "hand while it drives something with the other.",
        (254.00, 228.60), size=1.8, color=(70, 70, 70, 1.0))

    sh.items.append([Sym("sheet_instances"),
                     [Sym("path"), "/", [Sym("page"), "1"]]])
    return sh


def project_file(path):
    pro = {
        "board": {"3dviewports": [], "design_settings": {"defaults": {}},
                  "layer_presets": [], "viewports": []},
        "boards": [],
        "cvpcb": {"equivalence_files": []},
        "libraries": {"pinned_footprint_libs": [], "pinned_symbol_libs": []},
        "meta": {"filename": os.path.basename(path), "version": 3},
        "net_settings": {
            "classes": [{
                "bus_width": 12.0, "clearance": 0.2, "diff_pair_gap": 0.25,
                "diff_pair_via_gap": 0.25, "diff_pair_width": 0.2,
                "line_style": 0, "microvia_diameter": 0.3,
                "microvia_drill": 0.1, "name": "Default", "pcb_color": "rgba(0, 0, 0, 0.000)",
                "schematic_color": "rgba(0, 0, 0, 0.000)", "track_width": 0.3,
                "via_diameter": 0.7, "via_drill": 0.35, "wire_width": 6.0}],
            "meta": {"version": 4}, "net_colors": None,
            "netclass_assignments": None, "netclass_patterns": []},
        "pcbnew": {"last_paths": {}, "page_layout_descr_file": ""},
        "schematic": {
            "annotate_start_num": 0,
            "bom_export_filename": "${PROJECTNAME}.csv",
            "bom_fmt_presets": [], "bom_fmt_settings": {}, "bom_presets": [],
            "bom_settings": {},
            "connection_grid_size": 50.0,
            "drawing": {"dashed_lines_dash_length_ratio": 12.0,
                        "dashed_lines_gap_length_ratio": 3.0,
                        "default_line_thickness": 6.0,
                        "default_text_size": 50.0,
                        "field_names": [],
                        "intersheets_ref_own_page": False,
                        "intersheets_ref_prefix": "",
                        "intersheets_ref_short": False,
                        "intersheets_ref_show": False,
                        "intersheets_ref_suffix": "",
                        "junction_size_choice": 3,
                        "label_size_ratio": 0.375,
                        "operating_point_overlay_i_precision": 3,
                        "operating_point_overlay_i_range": "~A",
                        "operating_point_overlay_v_precision": 3,
                        "operating_point_overlay_v_range": "~V",
                        "overbar_offset_ratio": 1.23,
                        "pin_symbol_size": 25.0,
                        "text_offset_ratio": 0.15},
            "legacy_lib_dir": "", "legacy_lib_list": [],
            "meta": {"version": 1},
            "net_format_name": "",
            "page_layout_descr_file": "",
            "plot_directory": "./build/plot/",
            "space_save_all_events": True,
            "spice_current_sheet_as_root": False,
            "spice_external_command": "spice \"%I\"",
            "spice_model_current_sheet_as_root": True,
            "spice_save_all_currents": False,
            "spice_save_all_dissipations": False,
            "spice_save_all_voltages": False,
            "subpart_first_id": 65, "subpart_id_separator": 0},
        "sheets": [[ROOT_UUID, "Root"]] +
                  [[ksch.uid("sheetsym:" + fn), title] for _, fn, title, _ in SHEETS],
        "text_variables": {},
    }
    with open(path, "w") as f:
        json.dump(pro, f, indent=2)


def main():
    lib = ksch.Lib()
    import importlib
    builders = {mod: importlib.import_module("sheet_" + mod)
                for mod, _, _, _ in SHEETS}

    out = []
    root = root_sheet(lib)
    out.append(root.write(os.path.join(ROOT_DIR, PROJECT + ".kicad_sch")))

    for mod, fn, title, page in SHEETS:
        sh = builders[mod].build(lib)
        sh._project = PROJECT
        sh._path = "/" + ROOT_UUID + "/" + ksch.uid("sheetsym:" + fn)
        sh.uuid = ksch.uid("sheetsym:" + fn)
        # rebuild instance paths now that the sheet uuid is final
        _fix_paths(sh)
        out.append(sh.write(os.path.join(ROOT_DIR, fn)))

    project_file(os.path.join(ROOT_DIR, PROJECT + ".kicad_pro"))
    for p in out:
        print("wrote", os.path.relpath(p, ROOT_DIR))


def _fix_paths(sh):
    for item in sh.items:
        if not (isinstance(item, list) and str(item[0]) == "symbol"):
            continue
        for sub in item:
            if isinstance(sub, list) and str(sub[0]) == "instances":
                sub[1][1] = sh._project
                sub[1][2][1] = sh._path


if __name__ == "__main__":
    main()
