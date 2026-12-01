"""D-Bus service that turns poller events into OSD signals.

Runs on the system bus: the daemon needs root for /proc/acpi/call, and a
system service is the natural home for that. The GNOME Shell extension runs
in the user session and subscribes to the OsdRequested signal.
"""
import logging
import os
import time

import gi

gi.require_version('Gio', '2.0')
from gi.repository import Gio, GLib  # noqa: E402

from . import acpi, features

log = logging.getLogger(__name__)

BUS_NAME = 'org.mechrevo.Mifs'
OBJECT_PATH = '/org/mechrevo/Mifs'
IFACE = 'org.mechrevo.Mifs'
UPOWER_KBD_IFACE = 'org.freedesktop.UPower.KbdBacklight'
EXTERNAL_KBD_SUPPRESS_SECS = 2.5

# Testing hook: set MIFS_OSD_SESSION_BUS=1 to use the session bus, so the
# daemon can be exercised without installing the root-owned system policy.
_USE_SESSION_BUS = os.environ.get('MIFS_OSD_SESSION_BUS') == '1'


def _bus_type():
    return Gio.BusType.SESSION if _USE_SESSION_BUS else Gio.BusType.SYSTEM

IFACE_XML = """
<node>
  <interface name="org.mechrevo.Mifs">
    <method name="GetState">
      <arg type="s" name="name" direction="in"/>
      <arg type="a{sv}" name="state" direction="out"/>
    </method>
    <method name="ListFeatures">
      <arg type="as" name="names" direction="out"/>
    </method>
    <signal name="OsdRequested">
      <arg type="a{sv}" name="params"/>
    </signal>
  </interface>
</node>
"""


class Service:
    def __init__(self):
        self._conn = None
        self._node_info = Gio.DBusNodeInfo.new_for_xml(IFACE_XML)
        self._loop = GLib.MainLoop()
        self._suppressed_kbd = {}
        self._upower_conn = None
        self._upower_sub_id = 0

    # -- bus plumbing ----------------------------------------------------
    def _on_bus_acquired(self, conn, _name):
        self._conn = conn
        conn.register_object(OBJECT_PATH, self._node_info.interfaces[0],
                             self._handle_method, None, None)
        log.info('acquired %s on the system bus', BUS_NAME)

    def _handle_method(self, _conn, _sender, _path, _iface, method, params,
                       invocation):
        if method == 'GetState':
            name = params.unpack()[0]
            value = acpi.get(name) if name in features.POLLED else None
            result = {}
            if value is not None:
                result['name'] = GLib.Variant('s', name)
                result['value'] = GLib.Variant('y', value)
                result['label'] = GLib.Variant(
                    's', features.VALUE_NAMES[name].get(value, '?'))
            invocation.return_value(
                GLib.Variant('(a{sv})', (result,)))
        elif method == 'ListFeatures':
            invocation.return_value(
                GLib.Variant('(as)', (list(features.POLLED),)))
        else:
            invocation.return_error_literal(
                Gio.DBusError, Gio.DBusError.UNKNOWN_METHOD, method)

    # -- external backlight tracking -------------------------------------
    def _subscribe_upower(self):
        """Suppress keyboard OSDs caused by desktop idle-dim/wake via UPower."""
        try:
            self._upower_conn = Gio.bus_get_sync(Gio.BusType.SYSTEM, None)
            self._upower_sub_id = self._upower_conn.signal_subscribe(
                None, UPOWER_KBD_IFACE,
                'BrightnessChangedWithSource', None, None,
                Gio.DBusSignalFlags.NONE,
                self._on_upower_kbd_changed,
            )
        except GLib.Error as exc:
            log.debug('UPower subscription unavailable: %s', exc)

    def _on_upower_kbd_changed(self, _conn, _sender, _path, _iface, _signal,
                               params):
        value, source = params.unpack()
        if source != 'external':
            return
        now = time.monotonic()
        self._suppressed_kbd = {
            lvl: exp for lvl, exp in self._suppressed_kbd.items() if exp >= now
        }
        self._suppressed_kbd[int(value)] = now + EXTERNAL_KBD_SUPPRESS_SECS
        log.debug('suppressing external kbd backlight level %d', value)

    # -- outbound --------------------------------------------------------
    def emit_osd(self, feature, value, icon):
        """Ask the shell to show an OSD for this feature value."""
        if feature == 'RGBKeyboardBrightness':
            now = time.monotonic()
            if self._suppressed_kbd.get(value, 0.0) >= now:
                self._suppressed_kbd.pop(value, None)
                log.info('ignoring external kbd backlight change (%d)', value)
                return
            self._suppressed_kbd.clear()

        if self._conn is None:
            log.warning('no bus connection; dropping OSD for %s', feature)
            return
        log.info('%s = 0x%02x -> %s', feature, value, icon)
        params = {
            'feature': GLib.Variant('s', feature),
            'value': GLib.Variant('y', value),
            'icon': GLib.Variant('s', icon),
            'label': GLib.Variant(
                's', features.VALUE_NAMES.get(feature, {}).get(value, '')),
        }
        try:
            self._conn.emit_signal(None, OBJECT_PATH, IFACE, 'OsdRequested',
                                   GLib.Variant('(a{sv})', (params,)))
        except GLib.Error as exc:
            log.warning('failed to emit OSD signal: %s', exc)

    # -- lifecycle -------------------------------------------------------
    def run(self):
        self._subscribe_upower()
        Gio.bus_own_name(_bus_type(), BUS_NAME,
                         Gio.BusNameOwnerFlags.NONE,
                         self._on_bus_acquired, None, None)
        try:
            self._loop.run()
        finally:
            if self._upower_conn is not None and self._upower_sub_id:
                self._upower_conn.signal_unsubscribe(self._upower_sub_id)
                self._upower_sub_id = 0
