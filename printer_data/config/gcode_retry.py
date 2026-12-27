# Retry a macro once if it fails
#
# Klipper macros have no way to catch an error: the first one ends the whole
# print. This adds one command:
#   _RETRY_ONCE RUN=<macro> RECOVER=<macro>
# It runs RUN. If that fails, it runs RECOVER and then RUN once more. An error
# in RECOVER or in the second RUN is passed on and ends the print as usual.
#
# Klipper loads this through a symlink in ~/klipper/klippy/extras/.
import logging

# "No trigger" means the bed or gantry was driven all the way without the
# probe or endstop switching, so the nozzle may have hit the bed. Never repeat
# that move.
NEVER_RETRY = ("No trigger",)

class GCodeRetry:
    def __init__(self, config):
        self.printer = config.get_printer()
        self.gcode = self.printer.lookup_object('gcode')
        self.gcode.register_command('_RETRY_ONCE', self.cmd_RETRY_ONCE)
    def cmd_RETRY_ONCE(self, gcmd):
        run = gcmd.get('RUN')
        recover = gcmd.get('RECOVER')
        try:
            self.gcode.run_script_from_command(run)
            return
        except self.printer.command_error as e:
            msg = str(e)
            if (self.printer.is_shutdown()
                or any(s in msg for s in NEVER_RETRY)):
                raise
        logging.info("gcode_retry: %s failed (%s), running %s",
                     run, msg, recover)
        gcmd.respond_info("%s failed: %s\nTrying once more" % (run, msg))
        self.gcode.run_script_from_command(recover)
        self.gcode.run_script_from_command(run)
        gcmd.respond_info("%s succeeded on the second try" % (run,))

def load_config(config):
    return GCodeRetry(config)
