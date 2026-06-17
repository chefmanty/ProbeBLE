import os.path
# import subprocess
import sys
import numpy as np
from numpy.lib.function_base import append
import serial
import serial.tools.list_ports as port_list
import serial.rs485 as rs485
import time
import datetime
import struct
import zlib
from typing import Dict
from . import cqlog
from . import cq60_probe_comm_common as pr
from progress.bar import IncrementalBar
from .. import cq60_fixture1 as f1

def process_pkt(addr:int, pkt_type:int, pkt_len:int, pkt:bytearray) -> Dict[str, bool]:
    # cqlog.debug("valid checksum: ", verify_pkt_checksum(pkt, pkt_len))
    data = pkt[4:pkt_len]
    ret = {"ack": False, "continue": True, "failed": False}
    # cqlog.debug(pkt_type)

    if pkt_type == pr.REBOOT_PKT or \
            pkt_type == pr.GENERIC_PKT_ACK or \
            pkt_type == pr.FW_UPDATE_START_PKT or \
            pkt_type == pr.FW_UPDATE_DATA_PKT or \
            pkt_type == pr.FW_UPDATE_END_PKT:

        cmd_result = int.from_bytes(
            data[0:1], byteorder='little', signed=False)
        # prev_pkt_checksum = int.from_bytes(data[1:3], byteorder='little', signed=False)
        # cqlog.debug("got ack with Checksum: ", checksum,  "Ack checksum: ", prev_pkt_checksum)
        # if checksum == prev_pkt_checksum:
        # cqlog.debug("got ack with Checksum: ", checksum,  "Ack checksum: ", prev_pkt_checksum)
        if cmd_result == 0:
            return True

    elif pkt_type == pr.CONSOLE_PKT:
        # cqlog.debug_pkt("Con data packet: ", data)
        con_str = data[:len(data)-2]
        cqlog.log("got con pkt: ", con_str.decode())

    # cqlog.debug("Checksum: ", checksum)
    return False


def validate_file(file_path:str, fw_type:str) -> bool:
    if not os.path.exists(file_path):
        cqlog.log("File not found:", file_path)
        return False

    if 'btl' in fw_type:
        if not '.bin' in file_path:
            cqlog.log("File is expecred to be a bin file")
            return False
    else:
        if not '.img' in file_path:
            cqlog.log("File is expecred to be a img file")
            return False

    return True


def append_image_header(file:bytearray) -> bytearray:
    # Image sginature to enable booting
    signature = bytes([0x70, 0x50])
    fw_len = len(file).to_bytes(2, byteorder='big')
    header = signature + bytes([0, 0, 0, 0]) + fw_len
    new_file = header + file
    return new_file


def update_probe_fw(file_path:str, ser:serial.Serial, fw_type:str) -> bool:
    if not validate_file(file_path, fw_type):
        cqlog.error('Invalid file:', file_path)
        return False

    fw = np.fromfile(file_path, dtype=np.uint8, count=-
                     1, sep='').tobytes()
    if 'btl' in fw_type:
        fw = append_image_header(fw)

    fw_size = len(fw)
    crc32 = zlib.crc32(fw)

    # cqlog.debug("File size:", fw_size)
    # cqlog.debug("fw update start, ", datetime.datetime.now())
    # cqlog.debug("Crc32: ", hex(crc32))

    bytes_sent = 0
    max_pkt_size = 256
    # chunks = int(fw_size/256)
    # if fw_size % 256:
    #     chunks += 1
    # chunk_id = 0

    if 'btl' in fw_type:
        init_fw_pkt = bytes([0x00, 0x00, 0x00, 0x00])  # Use 0x0 for bootloader
    else:
        # anything will work fine since the fw will take care of the addr
        init_fw_pkt = bytes([0x00, 0x80, 0x00, 0x00])

    init_fw_pkt += fw_size.to_bytes(4, byteorder='little')
    init_fw_pkt += crc32.to_bytes(4, byteorder='little')

    pkt = pr.send_pkt_to_probe(
        pr.PROBE_ADDR, pr.FW_UPDATE_START_PKT, init_fw_pkt, ser)
    pr.wait_for_pkt_ack(pkt, ser, 10)

    bar = IncrementalBar('Loading image', max=fw_size /
                         256, suffix='%(percent)d%%')

    while bytes_sent < fw_size:
        pkt_size = 256
        if bytes_sent + max_pkt_size >= fw_size:
            pkt_size = fw_size - bytes_sent

        pkt_data = fw[bytes_sent: bytes_sent + pkt_size]
        # cqlog.debug("data size to send: ", len(pkt_data))
        pkt_sent = pr.send_pkt_to_probe(
            pr.PROBE_ADDR, pr.FW_UPDATE_DATA_PKT, bytes(pkt_data), ser)
        bar.next()
        # cqlog.debug("fw update in progress bytes sent: ", bytes_sent)
        # time.sleep(0.1)
        result = pr.wait_for_pkt_ack(pkt_sent, ser, 1)
        if len(result) == 0:
            retries = 5
            retry_sucess = False
            while retries > 0:
                # cqlog.debug("command failed or timed out, retrying with pkt:", pkt_sent.hex())
                time.sleep(1)
                pkt_sent = pr.send_pkt_to_probe(
                    pr.PROBE_ADDR, pr.FW_UPDATE_DATA_PKT, bytes(pkt_data), ser)
                result = pr.wait_for_pkt_ack(pkt_sent, ser, 1)
                if not len(result) == 0:
                    retries = 0
                    retry_sucess = True
                else:
                    retries -= 1

            if retry_sucess == False:
                cqlog.log("command failed or timed out again, aborting")
                break

        # 200 msec delay since anything faster may crash the micro
        # time.sleep(0.5)
        bytes_sent += pkt_size
        # break;

    # cqlog.debug("fw transfer complete")
    bar.finish()
    pkt = pr.send_pkt_to_probe(pr.PROBE_ADDR, pr.FW_UPDATE_END_PKT, bytes(), ser)
    fw_finished_ack = pr.wait_for_pkt_ack(pkt, ser, 1)
    time.sleep(1)

    # cqlog.debug("fw update end, ", datetime.datetime.now())

    if not len(fw_finished_ack):
        cqlog.log("did not get fw end ack ")
        return False

    dev_fw_crc32 = struct.unpack(
        '<I', pr.extract_data_payload_from_pkt(fw_finished_ack))[0]
    if dev_fw_crc32 == crc32:
        cqlog.log("Firmware updated sucessfully ")
        return True
    else:
        cqlog.log("Firmware updated crc did not match:", dev_fw_crc32, crc32)
        return False

