import json
import os.path
import sys
import serial
import datetime
from typing import Dict
from . import cq60_probe_fw_update as prfw
from . import cq60_probe_comm_common as pr
from .. import cq60_fixture1 as f1
from . import cqlog

def load(serial_port:str, fw_btl_path:str, fw_app_path:str) -> Dict[str, bool]:
    cqlog.log("Starting image load:", datetime.datetime.now())
    start = datetime.datetime.utcnow()
    ser = serial.Serial(serial_port, baudrate=115200,
                        inter_byte_timeout=f1.serial_timeout_interbyte,
                        timeout=f1.serial_timeout)

    btl_flashed = False
    app1_flashed = False
    app2_flashed = False

    btl_retrys = 3
    while btl_retrys > 0:
        if prfw.update_probe_fw(fw_btl_path, ser, "btl"):
            btl_flashed = True
            cqlog.log("Bootloader flashed, proceeding")
            break
        else:
            btl_retrys -= 1
            cqlog.log("Bootloader flash failed, retrying")

    app1_retrys = 3
    while app1_retrys > 0:
        if prfw.update_probe_fw(fw_app_path, ser, "app"):
            app1_flashed = True
            cqlog.log("App1 flashed, proceeding")
            break
        else:
            app1_retrys -= 1
            cqlog.log("App1 flash failed, retrying")
    '''
    app2_retrys = 3
    while app2_retrys > 0:
        if prfw.update_probe_fw(fw_app_path, ser, "app"):
            app2_flashed = True
            cqlog.log("App2 flashed, proceeding")
            break
        else:
            app2_retrys -= 1
            cqlog.log("App2 flash failed, retrying")
    '''

    # cqlog.log("Flash results:  btl:", btl_flashed, " app1:", app1_flashed, " app2:", app2_flashed)

    end = datetime.datetime.utcnow()
    time_diff = end - start
    cqlog.log("Image Load complete in {0} seconds".format(time_diff.total_seconds()))

    #if btl_flashed and app1_flashed and app2_flashed:
    if btl_flashed and app1_flashed:
        cqlog.log('Rebooting probe after flashing firmware')
        pr.reboot_probe(ser)

    ret = {
        "btl_flashed": btl_flashed,
        "app1_flashed": app1_flashed,
        # "app2_flashed": app2_flashed,
    }
    cqlog.log(json.dumps(ret))

    ser.close()

    return ret
