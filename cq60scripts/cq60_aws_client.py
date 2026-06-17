import re
import requests
import json
import os
import sys

secrets = None

class AWSClient:
  def __init__(self):
    print("initialized AWS Client", flush=True)
    self.env = 'prod'

  def get_device(self, serial_number):
    currentDir = os.path.abspath(os.path.dirname(__file__))
    SECRETS_PATH = os.path.join(currentDir, './config/secrets.json')
    with open(SECRETS_PATH) as json_file:
      global secrets
      secrets = json.load(json_file)

    if secrets != None:
      url_suffix = 'devices'
      if 'PR' in serial_number:
        url_suffix  = 'probes'
      regInfo = secrets['awsRegApi'][self.env]
      url = regInfo["url"]
      key = regInfo["key"]
      header_data = { 'x-api-key': key }
      # https://devices-api.chefiq.com/v1/admin/devices?serial_number=ST61-CT0032249-001218
      full_url = url + url_suffix + '?serial_number={0}'.format(serial_number)
      data = {}
      req = requests.get(full_url, headers=header_data, data=json.dumps(data))
      if req.status_code == 200:
        print("HTTP Status Code: " + str(req.status_code), flush=True)
        resp = req.json()
        pretty1 = json.dumps(req.json())
        pretty2 = json.dumps(json.loads(pretty1), indent=2)
        print("resp '{0}'".format(pretty2), flush=True)
      else:
        print("ERROR::Failed to get device", flush=True)
        print("ERROR::Status: " + str(req.status_code))
        return None

    else:
      print("ERROR: could not load AWS API")


if __name__ == "__main__":
  serial_num = ''
  env = 'prod'
  if len(sys.argv) >= 4:
    cmd_type = sys.argv[1]
    env = sys.argv[2]
    serial_num = sys.argv[3]
  else:
    print("ERROR: Invalid arguments")
    print("Usage: cq60_aws_client.py cmd_type env serial_num")
    print("example: cq60_aws_client.py get_device prod ST61-CT0032249-001218")
    sys.exit()

  if cmd_type:
    try:
      if 'get_device' in cmd_type:
        client = AWSClient()
        client.env = env
        client.get_device(serial_num)
    except Exception as e:
        print("ERROR: command failed", e)

    sys.exit()





