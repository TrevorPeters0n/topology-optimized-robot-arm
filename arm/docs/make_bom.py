"""Bill of materials -> docs/BOM.md and docs/bom.csv.  python make_bom.py
'listed' = price read on the linked page on 2026-12-17; 'estimate' = no current US price found, my number."""
import csv, json, sys
from pathlib import Path
A = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(A))
Z, MO, SO = "https://www.zoro.com/gates-timing-belt-400-2mgt-09-400-2mgt-09/i/G316211715", "https://www.omc-stepperonline.com", "https://www.omc-stepperonline.com"
# group, item, part number, qty, unit price, supplier, url, status, where
B = [
 ("Motors and drives", "NEMA 17 stepper, 48 mm, 2 A, 0.59 N·m", "17HS19-2004S1", 4, 9.62, "StepperOnline", SO, "listed", "J1, J2, J3, J4"),
 ("Motors and drives", "NEMA 17 pancake, 21 mm, 1 A", "17HS08-1004S", 1, 11.99, "Newegg (StepperOnline)", "", "listed", "J5"),
 ("Motors and drives", "Closed-loop drive, CAN version", "MKS SERVO42D CAN", 5, 23.99, "AliExpress (Makerbase)", "https://www.aliexpress.com/item/1005005593922187.html", "listed", "one per motor"),
 ("Motors and drives", "USB-CAN adapter", "CANable 2.0", 1, 37.94, "openlightlabs (incl. $7.99 shipping)", "https://canable.io", "listed", "laptop"),
 ("Motors and drives", "Gripper servo, 20 kg·cm, 180°", "DS3218MG", 1, 16.95, "eBay", "https://www.ebay.com/itm/173859633299", "listed", "gripper"),
 ("Reducers and belts", "Planetary 50:1, NEMA 23, 8 mm input, 14 mm output", "EG23-G50-D8", 1, 46.87, "StepperOnline", "https://www.stepperonline.co.uk", "listed", "J2"),
 ("Reducers and belts", "Planetary 50:1, NEMA 17, 5 mm input, 8 mm output", "EG17-G50", 1, 36.36, "StepperOnline", SO, "listed", "J3"),
 ("Reducers and belts", "Closed belt GT2, 200 mm, 9 mm wide", "200-2MGT-09", 2, 10.19, "Zoro (Gates)", "https://www.zoro.com", "listed", "J1 first stage, J2"),
 ("Reducers and belts", "Closed belt GT2, 400 mm, 9 mm wide", "400-2MGT-09", 1, 10.59, "Zoro (Gates)", Z, "listed", "J1 second stage"),
 ("Reducers and belts", "Closed belt GT2, 158 mm, 9 mm wide", "158-2GT-9", 1, 4.60, "123-3D (£3.50)", "https://www.123-3d.co.uk", "listed", "J3"),
 ("Reducers and belts", "Closed belt GT2, 380 mm, 9 mm wide", "380-2GT-9", 1, 8.00, "eBay / AliExpress", "", "estimate", "J4"),
 ("Reducers and belts", "Closed belt GT2, 200 mm, 6 mm wide", "200-2GT-6", 1, 4.00, "Amazon / eBay", "", "estimate", "J5"),
 ("Reducers and belts", "Pulley GT2 20T, 5 mm bore, 9-10 mm belt", "20T-5-10", 4, 6.71, "eBay", "", "listed", "J1, J2 motors; J3 both ends"),
 ("Reducers and belts", "Pulley GT2 20T, 8 mm bore, 9-10 mm belt", "20T-8-10", 1, 6.71, "eBay", "", "listed", "J1 countershaft"),
 ("Reducers and belts", "Pulley GT2 16T, 5 mm bore, 10 mm belt", "GT2-10 16T 5", 2, 6.71, "RobotShop / eBay", "https://robotshop.com/products/3d-printing-canada-usa-gt2-10-timing-belt-pulley-16t-inner-bore-5mm", "estimate", "J4, J5 motors"),
 ("Reducers and belts", "Pulley GT2 40T, 8 mm bore, 9-10 mm belt", "40T-8-10", 1, 6.71, "eBay", "", "listed", "J2 gearbox input"),
 ("Reducers and belts", "Pulley GT2 60T, 8 mm bore, 10 mm belt", "60T-8-10", 1, 6.83, "RobotShop", "https://www.robotshop.com", "listed", "J1 countershaft"),
 ("Reducers and belts", "Flange coupling, 14 mm bore, Ø47 flange", "14 mm flange coupling", 1, 14.00, "Amazon (uxcell)", "", "estimate", "J2 output"),
 ("Reducers and belts", "Flange coupling, 8 mm bore, Ø31 flange (2-pack)", "8 mm flange coupling", 1, 14.39, "Walmart", "https://www.walmart.com", "listed", "J3 output, 1 spare"),
 ("Bearings and shafts", "Taper roller bearing 40×68×19", "32008X", 2, 11.58, "bearing suppliers, eBay", "", "listed", "J1"),
 ("Bearings and shafts", "Deep groove bearing 30×42×7", "6806-2RS", 1, 6.45, "Zoro", "https://www.zoro.com", "listed", "J4"),
 ("Bearings and shafts", "Deep groove bearing 25×37×7", "6805-2RS", 2, 5.25, "RS (£3.91)", "https://uk.rs-online.com", "listed", "J5"),
 ("Bearings and shafts", "Deep groove bearing 8×22×7 (10-pack)", "608-2RS", 1, 6.79, "eBay", "", "listed", "J1 ×2, J2, J4"),
 ("Bearings and shafts", "Deep groove bearing 5×16×5", "625-2RS", 1, 2.00, "Amazon / eBay", "", "estimate", "J3 input cap"),
 ("Bearings and shafts", "Shaft Ø8 × 200 mm, cut to 68 and 66 mm", "8 mm precision shaft", 1, 4.59, "ServoCity / RobotShop", "https://www.robotshop.com/products/servocity-8mm-shaft-stainless-steel-200mm-length", "listed", "J1 countershaft, J2 stub"),
 ("Bearings and shafts", "Shaft Ø5 × 100 mm, cut to 67 mm", "5 mm precision shaft", 1, 3.00, "ServoCity", "https://www.servocity.com", "estimate", "J3 stub"),
 ("Bearings and shafts", "Rod Ø6 × 200 mm, cut to 2 × 88 mm", "6 mm precision shaft", 1, 4.00, "ServoCity", "https://www.servocity.com", "estimate", "gripper"),
 ("Locks", "Push-pull solenoid, 24 V, 10 mm stroke", "JF-0530B 24 V", 2, 8.00, "eBay / AliExpress", "https://fluxelectronix.com/?p=85878", "estimate", "J2, J3"),
 ("Locks", "Dowel pin Ø6 × 16, hardened", "ISO 8734 6×16", 2, 1.47, "boltsandnuts", "", "listed", "lock pins"),
 ("Electronics", "Supply 24 V 8.8 A", "Mean Well LRS-200-24", 1, 24.51, "Bravo Electro", "https://www.bravoelectro.com", "listed", "control box"),
 ("Electronics", "Power relay SPST-NO, 16 A 30 VDC", "Omron G2R-1A-E DC24", 1, 5.50, "Mouser / DigiKey", "https://omronfs.omron.com/en_US/ecb/products/pdf/en-g2r.pdf", "estimate", "K1"),
 ("Electronics", "E-stop, 22 mm, latching, **two NC contacts**", "Omron A22E-M-02", 1, 65.89, "Zoro", "https://www.zoro.com/omron-emergency-stop-push-button-22-mm-2nc-red-a22e-m-02/i/G1179193", "listed", "E-stop pod"),
 ("Electronics", "ESP32 board", "ESP32-WROOM-32 dev kit", 1, 8.99, "Waveshare", "https://www.waveshare.com", "listed", "base node"),
 ("Electronics", "CAN transceiver board, 3.3 V", "SN65HVD230", 1, 4.99, "Waveshare", "https://www.waveshare.com/product/iot-communication/wired-comm-converter/rs232-rs485-can-dali2/sn65hvd230-can-board.htm", "listed", "base node"),
 ("Electronics", "Regulators 5 V and 6 V, 2.5 A", "Pololu D24V22F5, D24V22F6", 2, 18.95, "Pololu", "https://www.pololu.com/product/2858", "listed", "logic, servo"),
 ("Electronics", "Current sensor board", "Adafruit 904 (INA219)", 1, 9.95, "Adafruit", "https://www.adafruit.com/product/904", "listed", "gripper force"),
 ("Electronics", "Fuse block, 6 way, with 2/3/5 A blade fuses", "ATO/ATC 6-way", 1, 12.48, "Del City ($8.48) + fuses", "https://www.delcity.net", "listed", "control box"),
 ("Electronics", "Mains inlet C14, switch and fuse, T5A fuse", "Bulgin BVB01/Z0000/11", 1, 14.47, "DigiKey", "https://www.digikey.com", "listed", "control box"),
 ("Electronics", "Circular connector, 10 pin, pair", "GX20-10", 1, 4.14, "Elecbee", "https://www.elecbee.com/en-9904-aviation-plug-socket-connector-gx20-10-pin-metal-straight-wire", "listed", "box to arm"),
 ("Electronics", "Hall switches (10-pack)", "A3144E", 1, 7.09, "Walmart", "https://www.walmart.com", "listed", "homing"),
 ("Electronics", "Perfboard, MOSFETs, 74AHCT125, capacitors, terminals", "see power_and_safety.md", 1, 12.00, "DigiKey", "https://www.digikey.com", "estimate", "base node"),
 ("Electronics", "Wire 18/20/22 AWG silicone, shielded pair, sleeving, ferrules", "", 1, 35.00, "Walmart / Amazon", "https://www.walmart.com", "estimate", "harness"),
 ("Fasteners", "Socket screws M5 × 120 (pack)", "DIN 912 M5×120", 1, 12.59, "Zoro", "https://www.zoro.com", "listed", "J1 spindle, 6 used"),
 ("Fasteners", "Screw kit M3-M5 (880 pcs)", "", 1, 14.03, "eBay", "", "listed", "everything else"),
 ("Fasteners", "Heat-set inserts M3/M4/M5 (305 pcs)", "", 1, 23.99, "Walmart", "https://www.walmart.com", "listed", "M3, M4"),
 ("Fasteners", "Magnets Ø6 × 3 mm (6), M8×45 bolt and nut, dowels Ø4 × 12 (2), M5×25 and M5×50 screws, threadlocker", "", 1, 16.00, "Amazon", "", "estimate", "homing, J4 axle, upper arm joint, J2 module"),
]
G = {}; [G.setdefault(b[0], []).append(b) for b in B]; tot = sum(b[3] * b[4] for b in B); est = sum(b[3] * b[4] for b in B if b[7] == "estimate")
def main():
    with open(A / "docs/bom.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f); w.writerow(["group", "item", "part number", "qty", "unit USD", "line USD", "supplier", "link", "price basis", "used in"]); [w.writerow([*b[:5], round(b[3] * b[4], 2), *b[5:]]) for b in B]
    t = [f"# Bill of materials\n\n**Total: ${tot:,.0f}** before shipping and tax, against the $600-1,000 budget. Filament is extra (about 2.2 kg of ABS, ≈$45).\n",
         f"Prices marked *listed* were read on 2026-12-17. *Estimate* means I found no current US price (${est:,.0f} of the total). Expect $40-80 of shipping across the suppliers.\n",
         "**Order first:** the two gearboxes, the two flange couplings, one drive and one solenoid. Their real dimensions feed the printed parts (see `hardware_checklist.md`).\n",
         "The same list as a spreadsheet: `bom.csv`.\n"]
    for g, r in G.items():
        t.append(f"\n## {g}: ${sum(b[3] * b[4] for b in r):,.2f}\n\n| Item | Part number | Qty | Unit | Line | Supplier | Price | Used in |\n|---|---|---|---|---|---|---|---|")
        t += [f"| {b[1]} | {b[2]} | {b[3]} | ${b[4]:.2f} | ${b[3] * b[4]:.2f} | {f'[{b[5]}]({b[6]})' if b[6] else b[5]} | {b[7]} | {b[8]} |" for b in r]
    t.append("\n## Where to save\n\n| Change | Saves | Cost of doing it |\n|---|---|---|\n| E-stop: DFRobot Y090 at $5.90 | $60 | Its page does not say whether it has two NC contacts. Without two, you lose the separate stop signal and the relay cut |\n| A CANable clone instead of the CANable 2.0 | ≈$20 | Firmware varies; check it enumerates as gs_usb or slcan |\n| Generic buck modules for the two Pololu regulators | ≈$30 | Worse tolerance to the servo's current spikes |\n")
    (A / "docs/BOM.md").write_text("\n".join(t), encoding="utf8"); print(f"total {tot:.2f}, estimates {est:.2f}", {g: round(sum(b[3] * b[4] for b in r), 2) for g, r in G.items()})
if __name__ == "__main__": main()
