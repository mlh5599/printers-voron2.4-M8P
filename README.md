# Voron2.4

## Current Configuration

### Frame
- [Voron 2 v2.4](https://vorondesign.com/voron2.4)
- Main Color - [Fusion Filaments MATTE ABS 1.5 Carbon Rod Black](https://www.fusionfilaments.com/shop/abs1-5175crb-1kg-abs-matte-filament-carbon-rod-black-7946?category=26#attribute_values=644,1089,1087,694,1091,695)
- Accent Color - [Fusion Filaments Matte ABS 1.5 Heavy Water Blue](https://www.fusionfilaments.com/shop/abs1-5175hwb-1kg-abs-matte-filament-heavy-water-blue-7948?category=26#attribute_values=1140,1089,1087,694,1091,695)
- [Voron2.4_Y_Endstop_Relocation](https://github.com/VoronDesign/VoronUsers/tree/main/printer_mods/hartk1213/Voron2.4_Y_Endstop_Relocation)

### Toolhead
- [Stealthburner Toolhead](https://vorondesign.com/voron_stealthburner) with Clockwork 2 extruder
- [Dragon High Flow v1](https://www.phaetus.com/en-us/products/dragon-hotend-hf)
- [TAP Leveling Sensor w/v2 PCB](https://github.com/VoronDesign/Voron-Tap) printed in [3DXTech PC-CF](https://www.3dxtech.com/products/carbonx-pc-cf-1)
- Hotend Mount printed in [Fiberology PA12-CF15](https://fiberlogy.com/en/fiberlogy-filaments/pa12cf_en/)
- PT1000 Temperature Sensor

### Build Surface
- 120v 650w Silocone Heater Mat
- Magnetic Double Sided PEI Spring Steel Sheet

### Motion
- Moons Nema 17 MS17HD6P420I-04 1.8° A/B/Z Motors
- Generic Kit Idlers and Pulleys 
- Generic Kit Linear Rails
- Gates Belts

### Electronics
- [BTT Manta M8P v2.0](https://github.com/bigtreetech/Manta-M8P)
- [BTT EBB SB2209 CAN (RP2040) v1.0](https://github.com/bigtreetech/EBB)
- [BTT TMC2209 tepper Motor Drivers (A/B/Z)](https://github.com/bigtreetech/BIGTREETECH-TMC2209-V1.2)

### Klipper Settings
- Can be found in the [KlipperBackup](https://github.com/mlh5599/printers-voron2.4-M8P/tree/KlipperBackup) branch

### Slicer Settings
- [OrcaSlicer](./Slicer%20Settings/OrcaSlicer/)

## Maintenance Log
- 2026-08-10: Re-enabled the filament motion sensor (previously disabled 2026-08-07 for false-triggering during active extrusion; root cause was never identified). Added `FILAMENT_MOTION_SUSPEND`/`FILAMENT_MOTION_RESUME` macros for manual toggling — unlike the runout sensor's `RUNOUT_SUSPEND`/`RUNOUT_RESUME`, this has no auto re-enable timer, since an unattended re-enable would just reintroduce the false-trigger problem mid-print.
- 2026-08-12: Removed Klippain Shake&Tune. Every attempted run threw a Klipper "MCU Timer Too Close" error, suspected to be the BTT CB1's limited processing headroom for accelerometer sampling — the plugin's own docs note its most conservative setting is meant to avoid exactly this on lower-end devices, and it still wasn't enough here. Removed the `[shaketune]` section from `printer.cfg`, the `[update_manager Klippain-ShakeTune]` block from `moonraker.conf`, the `~/klipper/klippy/extras/shaketune` symlink, and deleted `~/klippain_shaketune` and the leftover `ShakeTune_results/` data. Stock Klipper input shaping is untouched.
- 2026-12-26: Added an interruptible heat soak (`heat_soak.cfg`, plus edits to `_PRINT_START` in `print_sequence.cfg`). The old soak was a blocking `G4` loop, so nothing sent during it (including Cancel) ran until it finished. The soak now pauses the file and counts down on a timer, then rewinds to the `_PRINT_START` line to run leveling, meshing and purging. `SOAK_OVERRIDE` ends the soak immediately and `SOAK_OVERRIDE MINUTES=n` changes the time remaining; also added as "Skip Soak" in KlipperScreen's print menu. Prints show as "Paused" while soaking. No slicer changes needed.
- 2026-12-26: Turned the filament motion sensor's pause off again; it still false-triggers during normal feeding and tuning `detection_length` hasn't helped. `_motion_off_at_startup` in `filament_sensor.cfg` disables it after every restart (the runout switch sensor stays on). Added a small custom Klipper module, `filament_motion_logger.py` (kept in the config folder, symlinked into `~/klipper/klippy/extras/`), which logs every sensor pulse to `~/printer_data/logs/filament_motion.csv` and marks a `gap` wherever 10 mm of filament was commanded with no pulse. It never pauses a print. `MOTION_LOG_STATS` prints a summary. If a Klipper reinstall removes the symlink, Klipper won't start until it is recreated or the `[filament_motion_logger]` section is deleted.
- 2026-12-26: Filament runout pauses now keep the bed hot and the motors on for up to 12 hours, then cancel the print. Previously `_FILAMENT_RUNOUT` only extended the idle timeout to 6 hours; on 2026-12-10 a runout sat for about 9 hours, the timeout turned the motors off, and RESUME failed with "Must home axis first". The hold and the cancel live in `filament_sensor.cfg` (`_FILAMENT_RUNOUT`, `_RUNOUT_EXPIRE` and a custom `[idle_timeout]`); it won't cancel if the printer was used in the last 10 minutes. The hotend still cools at the start of the pause, and cools again after 10 idle minutes if heated by hand. Manual pauses and M600 keep the normal 10 minute timeout. Takes effect at the next Klipper restart.
- 2026-12-26: `G32` (used by `_PRINT_START`) now retries once if homing or leveling fails, instead of losing the print after a long heat soak: dock Klicky, move to the bed center, pick it up again, re-home, and run QGL again. A second failure ends the print as before. It does not retry "No trigger" errors, because the nozzle may have been driven into the bed. Macros can't catch errors, so this uses a small Klipper module, `gcode_retry.py`, symlinked into `~/klipper/klippy/extras/`; without that link Klipper won't start (remove `[gcode_retry]` and the `_RETRY_ONCE` line in `print_sequence.cfg` to undo). Takes effect at the next Klipper restart.

## Mod's I Want
- [Galileo 2 Extruder](https://github.com/JaredC01/Galileo2)
- [Chaotic Labs CNC TAP V2](https://www.chaoticlab.com/products/cnc-voron-tap)
- [Voron LED diffuser](https://www.printables.com/model/217102-voron-led-diffuser)
- Better Rails?
- Better Idlers/Pulleys?
v