import asyncio
from datetime import datetime
from asyncio.tasks import sleep
# from bleak import BleakScanner
import functools as func
import struct
import sys
import json
import serial
import re

ble_addr_filter = None
devices_found = []


def print_pkt(header_str, pkt):
    print_str = ' '.join(["{:02x}".format(x) for x in pkt])
    print(header_str + print_str)


def parse_json_bt_dev_data(bt_dev_data):
    regex_match = re.match(r".*(\{.+\})", bt_dev_data, flags=re.M | re.S)
    # print(regex_match)
    if regex_match and regex_match.group(1):
        data = json.loads(regex_match.group(1))
        # print('json data:', data)
        return data

    return {}

def get_rssi_avg(rssi_data):
    if len(rssi_data) == 0:
        return -999

    def sum(a, b): return a + b
    avg_rssi = func.reduce(sum, rssi_data) / len(rssi_data)
    avg_rssi = round(avg_rssi, 1)
    return avg_rssi

def get_bt_test_data(ser, timeout, rssi_cutoff):
    global ble_addr_filter
    start_time = datetime.now()
    all_channels_rx = False
    dev_rssi_data_37 = []
    dev_rssi_data_38 = []
    dev_rssi_data_39 = []

    while not all_channels_rx:
        bt_dev_data = ser.read(600)

        if len(bt_dev_data) > 2:
            bt_dev_strs = bt_dev_data.decode("ascii").splitlines()
            # print('bt_dev_strs:', bt_dev_strs)

            for dev_data_str in bt_dev_strs:
                dev_data = parse_json_bt_dev_data(dev_data_str)
                if dev_data:
                    # print('dev addr:', dev_data["addr"])
                    if ble_addr_filter and dev_data["addr"] == ble_addr_filter and dev_data["name"] == 'CQ60':
                        if dev_data["ch"] == 37:
                            dev_rssi_data_37.append(dev_data["rssi"])
                        elif dev_data["ch"] == 38:
                            dev_rssi_data_38.append(dev_data["rssi"])
                        elif dev_data["ch"] == 39:
                            dev_rssi_data_39.append(dev_data["rssi"])

        # Get two samples per channel
        if len(dev_rssi_data_37) >= 2 and len(dev_rssi_data_38) >= 2 and len(dev_rssi_data_39) >= 2:
            all_channels_rx = True

        time_diff = datetime.now() - start_time
        if time_diff.total_seconds() > timeout:
            break

    rssi_37 = get_rssi_avg(dev_rssi_data_37)
    rssi_38 = get_rssi_avg(dev_rssi_data_38)
    rssi_39 = get_rssi_avg(dev_rssi_data_39)

    ble_test_passed = False
    if all_channels_rx and rssi_37 > rssi_cutoff and rssi_38 > rssi_cutoff and rssi_38 > rssi_cutoff:
        ble_test_passed = True

    return {
        "ble_test_pass": ble_test_passed,
        "dev_mac": ble_addr_filter,
        "rssi_37": rssi_37,
        "rssi_38": rssi_38,
        "rssi_39": rssi_39
    }


if __name__ == "__main__":
    is_ble_test = False
    if len(sys.argv) == 5:
        is_ble_test = True
        serial_port = sys.argv[1]
        timeout = int(sys.argv[2])
        rssi_cutoff = int(sys.argv[3])
        ble_addr_filter = sys.argv[4].upper()
        print("Prod BLE test with timeout:", "port:", serial_port,
              timeout, "cutoff:", rssi_cutoff, "mac:", ble_addr_filter)
    else:
        print("ERROR: Invalid arguments")
        sys.exit()

    try:
        ser = serial.Serial(serial_port, baudrate=921600, timeout=.1)
    except Exception as e:
        print("ERROR:", e)
        sys.exit()

    try:
        test_data = get_bt_test_data(ser, timeout, rssi_cutoff)
        print(json.dumps(test_data, sort_keys=False, indent=4))

    except Exception as e:
        print("ERROR:", e)

    ser.close()
