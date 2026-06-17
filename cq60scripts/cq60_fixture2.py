import RPi.GPIO as GPIO
import sys
import serial
import subprocess
from smbus import SMBus
import cqlog
import cqgpio

gpios = {
  "UART_ENABLE_1"   : 16,
  "UART_ENABLE_2"   : 17,
  "UART_ENABLE_3"   : 18,
  "UART_ENABLE_4"   : 19,
  "VCHARGE_ENn_1"   : 23,
  "VCHARGE_ENn_2"   : 25,
  "VCHARGE_ENn_3"   : 26,
  "VCHARGE_ENn_4"   : 27,
  "ID0"             : 20,
  "ID1"             : 21,
  "ID2"             : 22,
}

serial_port_map = {
  'A': '/dev/ttyAMA1',
  'B': '/dev/ttyAMA2',
  'C': '/dev/ttyAMA3',
  'D': '/dev/ttyAMA4'
}

serial_timeout = 0.01
serial_timeout_boot = 0.2
serial_timeout_long = 2
serial_timeout_interbyte = 0.001

probe_num_map = {
  'A': 1,
  'B': 2,
  'C': 3,
  'D': 4,
}

led_slave_addr = 0x46
led_register_map = {
  "PROBE_LED_Rn_1"   : 0x02,
  "PROBE_LED_Gn_1"   : 0x03,
  "PROBE_LED_Bn_1"   : 0x04,
  "PROBE_LED_Rn_2"   : 0x05,
  "PROBE_LED_Gn_2"   : 0x06,
  "PROBE_LED_Bn_2"   : 0x07,
  "PROBE_LED_Rn_3"   : 0x08,
  "PROBE_LED_Gn_3"   : 0x09,
  "PROBE_LED_Bn_3"   : 0x0A,
  "PROBE_LED_Rn_4"   : 0x0B,
  "PROBE_LED_Gn_4"   : 0x0C,
  "PROBE_LED_Bn_4"   : 0x0D,
}

def comm_enable(probe_id:str = ""):
  if probe_id == "A" or probe_id == "":
    cqgpio.set_enable(gpios["UART_ENABLE_1"], True)
    cqgpio.set_enable(gpios["VCHARGE_ENn_1"], True)
  if probe_id == "B" or probe_id == "":
    cqgpio.set_enable(gpios["UART_ENABLE_2"], True)
    cqgpio.set_enable(gpios["VCHARGE_ENn_2"], True)
  if probe_id == "C" or probe_id == "":
    cqgpio.set_enable(gpios["UART_ENABLE_3"], True)
    cqgpio.set_enable(gpios["VCHARGE_ENn_3"], True)
  if probe_id == "D" or probe_id == "":
    cqgpio.set_enable(gpios["UART_ENABLE_4"], True)
    cqgpio.set_enable(gpios["VCHARGE_ENn_4"], True)

def charge_enable(probe_id:str = ""):
  if probe_id == "A" or probe_id == "":
    cqgpio.set_enable(gpios["UART_ENABLE_1"], False)
    cqgpio.set_enable(gpios["VCHARGE_ENn_1"], False)
  if probe_id == "B" or probe_id == "":
    cqgpio.set_enable(gpios["UART_ENABLE_2"], False)
    cqgpio.set_enable(gpios["VCHARGE_ENn_2"], False)
  if probe_id == "C" or probe_id == "":
    cqgpio.set_enable(gpios["UART_ENABLE_3"], False)
    cqgpio.set_enable(gpios["VCHARGE_ENn_3"], False)
  if probe_id == "D" or probe_id == "":
    cqgpio.set_enable(gpios["UART_ENABLE_4"], False)
    cqgpio.set_enable(gpios["VCHARGE_ENn_4"], False)

def ble_enable(probe_id:str = ""):
  if probe_id == "A" or probe_id == "":
    cqgpio.set_enable(gpios["UART_ENABLE_1"], False)
    cqgpio.set_enable(gpios["VCHARGE_ENn_1"], True)
  if probe_id == "B" or probe_id == "":
    cqgpio.set_enable(gpios["UART_ENABLE_2"], False)
    cqgpio.set_enable(gpios["VCHARGE_ENn_2"], True)
  if probe_id == "C" or probe_id == "":
    cqgpio.set_enable(gpios["UART_ENABLE_3"], False)
    cqgpio.set_enable(gpios["VCHARGE_ENn_3"], True)
  if probe_id == "D" or probe_id == "":
    cqgpio.set_enable(gpios["UART_ENABLE_4"], False)
    cqgpio.set_enable(gpios["VCHARGE_ENn_4"], True)

def reset_leds():
  slave_addr = int(led_slave_addr/2)
  reset_leds_i2c(SMBus(1), slave_addr)

def reset_leds_i2c(i2c:SMBus, slave_addr:int):
  set_led_i2c_byte(i2c, slave_addr, 0x00, 0x00)
  set_led_i2c_byte(i2c, slave_addr, 0x01, 0x3f)
  for led_id in led_register_map:
    set_led_i2c_byte(i2c, slave_addr, led_register_map[led_id], 0x00)

def set_led(led_id:str, state:int):
  slave_addr = int (led_slave_addr/2)
  led_addr = led_register_map[led_id]
  set_led_i2c(SMBus(1), slave_addr, led_addr, state)

def set_led_i2c_byte(i2c:SMBus, slave_addr:int, addr:int, value:int):
  max_retry = 100
  success = False
  for retry in range(0, max_retry):
    try:
      i2c.write_byte_data(slave_addr, addr, value)
      success = True
      break
    except Exception as e:
      continue
  # if retry > 0:
  #   cqlog.debug("Retries:", retry)
  if not(success):
    cqlog.debug("Unable to set LED register.  Make sure board is properly connected.", slave_addr, addr, value)

def set_led_i2c(i2c:SMBus, slave_addr:int, led_addr:int, state:int):
  val = 0x00
  if state == 1:
    val = 0x7F
  # cqlog.debug("writing {0}, {1}, {2}".format(hex(slave_addr), hex(led_addr), state))

  set_led_i2c_byte(i2c, slave_addr, 0x00, 0x00)
  set_led_i2c_byte(i2c, slave_addr, 0x01, 0x3f)
  set_led_i2c_byte(i2c, slave_addr, led_addr, val)
