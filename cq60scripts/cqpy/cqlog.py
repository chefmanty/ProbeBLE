import sys
import os
import datetime
import inspect
import json

log_file = None
log_debug = False

def timestamp():
  return datetime.datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")

def create(name:str):
  global log_file
  try:
    if log_debug:print("log opening: %s"%name)
    log_file = open(os.path.expanduser(name), 'w')
  except Exception as e:
    print("Exception writing log ", e)

def close():
  global log_file
  log_file.close()
  log_file = None

def log(*msgs, end:str="\n", ts:bool=False):
  global log_file
  msg_string = ""
  if ts:
    msg_string = timestamp()+' - '
  for msg in msgs:
    if len(msg_string) > 0:
      msg_string += " "
    msg_string += str(msg)
  print(msg_string, flush=True, end=end)
  if not(log_file is None):
    try:
      if ts:
        log_msg = "%s - %s\n"%(timestamp(), msg_string)
      else:
        log_msg = "%s\n"%msg_string
      log_file.write(log_msg)
    except Exception as e:
      print("Exception writing log ", e)

def log_json(json_object:dict, name:str = "", ts:bool=False):
  if len(name) > 0:
    msg = name + " = "
  else:
    msg = ""
  msg += str(json.dumps(json_object, indent=4))
  log(msg, ts=ts)

def debug(*msgs, ts:bool=False):
  if log_debug:
    log("DEBUG:", inspect.stack()[1].function+"():", *msgs, ts=ts)

def debug_json(json_object:dict, name:str = "", ts:bool=False):
  if len(name) > 0:
    msg = name + " = "
  else:
    msg = ""
  msg += str(json.dumps(json_object, indent=4))
  debug(msg, ts=ts)

def error(*msgs, ts:bool=False):
  global log_file
  msg_string = ""
  for msg in msgs:
    if len(msg_string) > 0:
      msg_string += " "
    msg_string += str(msg)
  print(msg_string, flush=True, file=sys.stderr)
  if not(log_file is None):
    try:
      now = datetime.datetime.utcnow().isoformat()
      log_msg = "%s - %s \n"%(now, msg_string)
      log_file.write(log_msg)
    except Exception as e:
      print("Exception writing log ", e, file=sys.stderr)

def set_debug(new_state:bool = True):
  global log_debug
  log_debug = new_state

def pkt(header_str:str, pkt:bytearray):
    print_str = ' '.join(["{:02x}".format(x) for x in pkt])
    log(header_str + print_str)

def debug_pkt(header_str:str, pkt:bytearray, ts:bool=False):
  if log_debug:
    print_str = ' '.join(["{:02x}".format(x) for x in pkt])
    log("DEBUG:", inspect.stack()[1].function+"():", header_str+print_str, ts=ts)

def test_progress(test_name:str, subtest:any, percent:int, message:str = " ", ts:bool=False):
  log("TestProgress: {0}||{1}||{2}||{3}||end".format(test_name, subtest, percent, message), ts=ts)

def test_fail(test_name:str, subtest:any, message:str = " ", ts:bool=False):
  log("TestFail: {0}||{1}||{2}||end".format(test_name, subtest, message), ts=ts)

def test_pass(test_name:str, subtest:any, message:str = " ", ts:bool=False):
  log("TestPass: {0}||{1}||{2}||end".format(test_name, subtest, message), ts=ts)

def test_skip(test_name:str, subtest:any, message:str = " ", ts:bool=False):
  log("TestSkip: {0}||{1}||{2}||end".format(test_name, subtest, message), ts=ts)

def test_complete(test_name:str, message:str = " ", ts:bool=False):
  log("TestComplete: {0}||{1}||end".format(test_name, message), ts=ts)

