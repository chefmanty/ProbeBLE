#!/usr/bin/python3
import sys
import os
import serial
import time
from smbus import SMBus
import cq60_fixture1 as f1
from .cqpy import cqgpio
from .cqpy import cqlog
from .cqpy import cq60_prod_commands as pd

def usage():
  print("Usage:")
  print("  f1_commands.py <fixture:A|B|C|D> <probe:0-7> ping_probe")
  print("  f1_commands.py <fixture:A|B|C|D> <probe:0-7> fw_info")
  print("  f1_commands.py <fixture:A|B|C|D> <probe:0-7> boot_info")
  print("  f1_commands.py <fixture:A|B|C|D> <probe:0-7> temp_data")
  print("  f1_commands.py <fixture:A|B|C|D> <probe:0-7> adc_data")
  print("  f1_commands.py <fixture:A|B|C|D> <probe:0-7> get_hw")
  print("  f1_commands.py <fixture:A|B|C|D> <probe:0-7> get_mac")
  print("  f1_commands.py <fixture:A|B|C|D> <probe:0-7> set_mac XX:XX:XX:XX:XX:XX\"")
  print("  f1_commands.py <fixture:A|B|C|D> <probe:0-7> get_serial")
  print("  f1_commands.py <fixture:A|B|C|D> <probe:0-7> set_serial \"SERIAL-NUMBER\"")
  print("  f1_commands.py <fixture:A|B|C|D> <probe:0-7> get_ble_config")
  print("  f1_commands.py <fixture:A|B|C|D> <probe:0-7> set_ble_config <pkt_mask:0|1|2|3|4|5|7|8|16|19|21|23|27|29|31>")
  print("  f1_commands.py <fixture:A|B|C|D> <probe:0-7> get_serv_ver")
  print("  f1_commands.py <fixture:A|B|C|D> <probe:0-7> get_ble_test")
  print("  f1_commands.py <fixture:A|B|C|D> <probe:0-7> set_ble_test <enable:0|1> <channel:0|1|2|3> <interval:#ms>")
  print("  f1_commands.py <fixture:A|B|C|D> <probe:0-7> get_prod_flags")
  print("  f1_commands.py <fixture:A|B|C|D> <probe:0-7> set_prod_flags <testid:#> <passed:True|False")
  print("  f1_commands.py <fixture:A|B|C|D> <probe:0-7> clear_prod_flags <testid:#>")
  print("  f1_commands.py <fixture:A|B|C|D> <probe:0-7> get_name")
  print("  f1_commands.py <fixture:A|B|C|D> <probe:0-7> set_name \"new name\"")
  print("  f1_commands.py <fixture:A|B|C|D> <probe:0-7> get_uptime")
  print("  f1_commands.py <fixture:A|B|C|D> <probe:0-7> reboot")
  print("  f1_commands.py <fixture:A|B|C|D> <probe:0-7> hibernate")
  print("  f1_commands.py <fixture:A|B|C|D> <probe:0-7> fw_update <type:app|btl> \"path/to/fw/file.img\"")
  print("  f1_commands.py <fixture:A|B|C|D> <probe:0-7> get_config")
  print("  f1_commands.py <fixture:A|B|C|D> <probe:0-7> set_config \"path/to/config.json\"")
  print("  f1_commands.py <fixture:A|B|C|D> <probe:0-7> power_cycle")
  # print("  f1_commands.py <fixture:A|B|C|D> <probe:0-7> prodmode")

if len(sys.argv) >= 4:
  fixture_id = str(sys.argv[1]).upper()
  probe = int(sys.argv[2])
  cmd_type = sys.argv[3]
else:
  cqlog.error("Invalid arguments")
  usage()
  sys.exit()

serial_port = f1.serial_port_map[fixture_id]
slave_addr_io_expander = int(f1.io_expander_slave_addr_map[fixture_id] / 2)
enable_gpio = f1.enable_pin_map[fixture_id]

i2cbus = SMBus(1)
f1.configure_io_expander(i2cbus, slave_addr_io_expander)

cqgpio.set_enable(enable_gpio, False)

i2cbus.write_byte_data(slave_addr_io_expander, 0x01, f1.temp_reading_probe_mask[probe])

# turn on both LEDs to indicate which probe is being tested
f1.reset_leds(fixture_id)
f1.set_led(fixture_id, "LED_PASS_"+str(probe+1), 1)
f1.set_led(fixture_id, "LED_FAIL_"+str(probe+1), 1)

try:
  ser = serial.Serial(serial_port, baudrate=115200, inter_byte_timeout=f1.serial_timeout_interbyte, timeout=f1.serial_timeout)
except Exception as e:
  cqlog.error(e)
  sys.exit()

f1.set_led(fixture_id, "LED_TESTING", 1)

if cmd_type:
  try:
    if 'ping_probe' in cmd_type:
      ret = pd.check_probe_presence_and_info(ser, print_json=True)

    elif 'fw_info' in cmd_type:
      ret = pd.get_probe_fw_info(ser, print_json=True)

    elif 'boot_info' in cmd_type:
      pd.get_probe_boot_info(ser, print_json=True)

    elif 'temp_data' in cmd_type:
      pd.get_probe_serv_data(ser, True, print_json=True)

    elif 'adc_data' in cmd_type:
      pd.get_probe_serv_data(ser, False, print_json=True)

    elif 'get_hw' in cmd_type:
      pd.get_probe_hw_info(ser, print_json=True)

    elif 'get_mac' in cmd_type:
      pd.get_bt_mac_on_probe(ser, print_json=True)

    elif 'set_mac' in cmd_type:
      mac = sys.argv[4]
      pd.set_bt_mac_on_probe(ser, mac, print_json=True)

    elif 'set_serial' in cmd_type:
      sn = sys.argv[4]
      pd.set_serial_number_on_probe(ser, sn, print_json=True)

    elif 'get_serial' in cmd_type:
      pd.get_serial_on_probe(ser, print_json=True)

    elif 'set_ble_config' in cmd_type:
      ble_config = sys.argv[4]
      pd.set_ble_config_on_probe(ser, int(ble_config), print_json=True)

    elif 'get_serv_ver' in cmd_type:
      pd.get_serv_data_version(ser, print_json=True)

    elif 'get_ble_test' in cmd_type:
      pd.get_ble_test_on_probe(ser, print_json=True)

    elif 'set_ble_test' in cmd_type:
      enable = int(sys.argv[4])
      cha = int(sys.argv[5])
      intv = int(sys.argv[6])
      pd.set_ble_test_on_probe(ser, enable, cha, intv, print_json=True)

    elif 'get_prod_flags' in cmd_type:
      pd.get_prod_test_flags_on_probe(ser, print_json=True)

    elif 'set_prod_flags' in cmd_type:
      test_id = int(sys.argv[4])
      passed = sys.argv[5] == 'True'
      pd.set_prod_test_flags_on_probe(ser, test_id, passed, print_json=True)

    elif 'clear_prod_flags' in cmd_type:
      test_id = int(sys.argv[4])
      pd.clear_prod_test_flags_on_probe(ser, test_id, print_json=True)

    elif 'get_name' in cmd_type:
      pd.get_probe_name(ser, print_json=True)

    elif 'set_name' in cmd_type:
      name_to_set = sys.argv[4]
      ret = pd.set_probe_name(ser, name_to_set, print_json=True)

    elif 'get_uptime' in cmd_type:
      pd.get_probe_uptime(ser, print_json=True)

    elif 'reboot' in cmd_type:
      pd.reboot(ser, print_json=True)

    elif 'hibernate' in cmd_type or 'sleep' in cmd_type:
      pd.hibernate_probe(ser, print_json=True)

    elif 'power_cycle' in cmd_type:
      cqgpio.set_enable(enable_gpio, True)
      time.sleep(1)
      cqgpio.set_enable(enable_gpio, False)

    else:
      usage()
  except Exception as e:
    cqlog.error("command failed", e)

ser.close()
sys.exit()
