# Passive logger for a filament motion (encoder) sensor
#
# Watches the same pin as [filament_motion_sensor] and writes one CSV row
# per pulse edge. It never pauses a print or runs gcode.
#
# Row events:
#   edge   sensor changed state
#   gap    gap_length of filament was commanded with no edge, i.e. the point
#          where a real motion sensor would have paused the print
#   print  extruder activity started / stopped (state column = 1 / 0)
#
# Klipper loads this through a symlink in ~/klipper/klippy/extras/.
import logging, logging.handlers, os, queue, threading, time

POLL_TIME = .250
HEADER = ("time,event,state,e_pos,e_since_edge,s_since_edge,e_speed,"
          "x,y,z,file_pos")

class LogWriter:
    # File writes happen in a background thread so that slow storage can
    # never stall Klipper's main thread.
    def __init__(self, filename):
        self.handler = logging.handlers.RotatingFileHandler(
            filename, maxBytes=20 * 1024 * 1024, backupCount=3, delay=True)
        self.handler.setFormatter(logging.Formatter("%(message)s"))
        self.queue = queue.Queue()
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()
    def write(self, line):
        self.queue.put_nowait(line)
    def _run(self):
        while 1:
            line = self.queue.get()
            if line is None:
                self.handler.close()
                return
            self.handler.handle(logging.LogRecord(
                "motion", logging.INFO, "", 0, line, None, None))
    def stop(self):
        self.queue.put_nowait(None)
        self.thread.join(2.)

class FilamentMotionLogger:
    def __init__(self, config):
        self.printer = config.get_printer()
        self.reactor = self.printer.get_reactor()
        self.extruder_name = config.get('extruder', 'extruder')
        self.gap_length = config.getfloat('gap_length', 10., above=0.)
        filename = os.path.expanduser(
            config.get('log_file', '~/printer_data/logs/filament_motion.csv'))
        pin = config.get('switch_pin')
        # The real sensor uses this pin too
        self.printer.lookup_object('pins').allow_multi_use_pin(
            pin.strip().lstrip('^~!'))
        buttons = self.printer.load_object(config, 'buttons')
        buttons.register_buttons([pin], self._edge_event)
        self.motion_report = self.printer.load_object(config, 'motion_report')
        self.extruder = self.mcu = self.sdcard = self.poll_timer = None
        self.state = 0
        self.last_e = self.last_time = None
        self.in_gap = False
        self._reset_stats()
        self.writer = LogWriter(filename)
        self.writer.write(HEADER)
        reh = self.printer.register_event_handler
        reh('klippy:ready', self._handle_ready)
        reh('klippy:disconnect', self.writer.stop)
        reh('idle_timeout:printing', self._handle_printing)
        reh('idle_timeout:ready', self._handle_not_printing)
        reh('idle_timeout:idle', self._handle_not_printing)
        self.printer.lookup_object('gcode').register_command(
            'MOTION_LOG_STATS', self.cmd_MOTION_LOG_STATS,
            desc=self.cmd_MOTION_LOG_STATS_help)
    def _reset_stats(self):
        self.edges = self.gaps = 0
        self.spacing_sum = self.max_spacing = 0.
    def _handle_ready(self):
        self.extruder = self.printer.lookup_object(self.extruder_name)
        self.mcu = self.printer.lookup_object('mcu')
        self.sdcard = self.printer.lookup_object('virtual_sdcard', None)
        self.poll_timer = self.reactor.register_timer(self._poll_event)
        self.last_time = self.reactor.monotonic()
        self.last_e = self._extruder_pos(self.last_time)
    def _extruder_pos(self, eventtime):
        return self.extruder.find_past_position(
            self.mcu.estimated_print_time(eventtime))
    def _log(self, eventtime, event, state, e_pos):
        de = e_pos - self.last_e
        dt = eventtime - self.last_time
        xyz = speed = ""
        ptime = self.mcu.estimated_print_time(eventtime)
        trapqs = self.motion_report.dtrapqs
        if 'toolhead' in trapqs:
            pos, vel = trapqs['toolhead'].get_trapq_position(ptime)
            if pos is not None:
                xyz = "%.1f,%.1f,%.2f" % tuple(pos[:3])
        if self.extruder_name in trapqs:
            pos, vel = trapqs[self.extruder_name].get_trapq_position(ptime)
            if vel is not None:
                speed = "%.2f" % (vel,)
        file_pos = ""
        if self.sdcard is not None and self.sdcard.is_active():
            file_pos = self.sdcard.file_position
        # eventtime may be slightly in the past; shift wall time to match
        wall = time.time() - (self.reactor.monotonic() - eventtime)
        stamp = "%s.%03d" % (time.strftime("%Y-%m-%d %H:%M:%S",
                                           time.localtime(wall)),
                             int(wall * 1000.) % 1000)
        self.writer.write("%s,%s,%d,%.3f,%.3f,%.3f,%s,%s,%s" % (
            stamp, event, state, e_pos, de, dt, speed, xyz or ",,", file_pos))
    def _edge_event(self, eventtime, state):
        self.state = state
        if self.poll_timer is None:
            # Initial pin state reported before startup finished
            return
        try:
            e_pos = self._extruder_pos(eventtime)
            self._log(eventtime, "edge", state, e_pos)
            spacing = e_pos - self.last_e
            self.edges += 1
            self.spacing_sum += spacing
            self.max_spacing = max(self.max_spacing, spacing)
            self.last_e, self.last_time = e_pos, eventtime
            self.in_gap = False
        except Exception:
            logging.exception("filament_motion_logger edge")
    def _poll_event(self, eventtime):
        try:
            e_pos = self._extruder_pos(eventtime)
            if not self.in_gap and e_pos - self.last_e >= self.gap_length:
                self.in_gap = True
                self.gaps += 1
                self.max_spacing = max(self.max_spacing, e_pos - self.last_e)
                self._log(eventtime, "gap", self.state, e_pos)
        except Exception:
            logging.exception("filament_motion_logger poll")
            return self.reactor.NEVER
        return eventtime + POLL_TIME
    def _activity(self, active):
        if self.poll_timer is None:
            return
        try:
            now = self.reactor.monotonic()
            self._log(now, "print", active, self._extruder_pos(now))
        except Exception:
            logging.exception("filament_motion_logger activity")
        self.reactor.update_timer(
            self.poll_timer, self.reactor.NOW if active else self.reactor.NEVER)
    def _handle_printing(self, print_time):
        self._activity(1)
    def _handle_not_printing(self, print_time):
        self._activity(0)
    def get_status(self, eventtime):
        return {'edges': self.edges, 'gaps': self.gaps,
                'average_spacing': (round(self.spacing_sum / self.edges, 3)
                                    if self.edges else 0.),
                'max_spacing': round(self.max_spacing, 3)}
    cmd_MOTION_LOG_STATS_help = (
        "Report motion sensor pulse statistics (RESET=1 to clear)")
    def cmd_MOTION_LOG_STATS(self, gcmd):
        s = self.get_status(None)
        gcmd.respond_info(
            "Motion sensor: %d edges, average %.2f mm apart, longest %.2f mm,"
            " %d gaps over %.1f mm" % (
                s['edges'], s['average_spacing'], s['max_spacing'],
                s['gaps'], self.gap_length))
        if gcmd.get_int('RESET', 0):
            self._reset_stats()

def load_config(config):
    return FilamentMotionLogger(config)
