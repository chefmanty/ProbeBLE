import RPi.GPIO as GPIO
from . import cqlog

GPIO.setwarnings(False)
GPIO.setmode(GPIO.BCM)

# Set the enable PIN on CN1 - THIS PIN IS ACTIVE LOW
# Parameters:
# - pin: the GPIO on the Raspberry Pi (we are using 16-19)
# - value: true for enable high, false for enable low
def set_enable(pin:int, value:bool):
  # cqlog.debug("Enable Pin {0} set to {1}".format(pin, value))
  GPIO.setup(pin, GPIO.OUT)
  if value:
    GPIO.output(pin, GPIO.HIGH)
  else:
    GPIO.output(pin, GPIO.LOW)
