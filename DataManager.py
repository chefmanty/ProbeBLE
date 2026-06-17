#!/bin/python3
import time
import numpy as np

class DataManager():
  def __init__(self, vDataKeyList: list):
    self._INITIAL_SIZE = 5
    self._vDataKeys = []
    self._DataItems = {}
    self._vDataKeys = vDataKeyList

  def addDataItem(self, key: str):
    self._DataItems[key] = {}
    for s in self._vDataKeys:
      self._DataItems[key][s] = { 'n': 0, 't': np.empty(self._INITIAL_SIZE), 'v': np.empty(self._INITIAL_SIZE) }

  def appendData(self, key: str, data: dict, t: float = 0.0):
    if t == 0.0:
      if 'time' in data:
        t = data['time']
      else:
        t = time.time()
    if not key in self._DataItems:
      self.addDataItem(key)
    for dataKey in data:
      if data[dataKey] is None:
        continue # skip empty values
      if dataKey in self._DataItems[key]:
        n = self._DataItems[key][dataKey]['n']
        if n >= self._DataItems[key][dataKey]['t'].shape[0]:
          tmp = self._DataItems[key][dataKey]['t']
          self._DataItems[key][dataKey]['t'] = np.empty(n*2)
          self._DataItems[key][dataKey]['t'][:n] = tmp

          tmp = self._DataItems[key][dataKey]['v']
          self._DataItems[key][dataKey]['v'] = np.empty(n*2)
          self._DataItems[key][dataKey]['v'][:n] = tmp
        self._DataItems[key][dataKey]['t'][n] = t
        self._DataItems[key][dataKey]['v'][n] = data[dataKey]
        self._DataItems[key][dataKey]['n'] = n+1

  def resetItem(self, key: str):
    if not key in self._DataItems:
      self.addDataItem(key)
    for dataKey in self._DataItems[key]:
      self._DataItems[key][dataKey]['n'] = 0

  def getData(self, key: str, dataKey: str):
    n = self._DataItems[key][dataKey]['n']
    return [ self._DataItems[key][dataKey]['t'][:n], self._DataItems[key][dataKey]['v'][:n] ]

  def getLast(self, key: str):
    ret = { 't': 0 }
    t = 0
    for dataKey in self._DataItems[key]:
      n = self._DataItems[key][dataKey]['n']
      if n:
        t = max(t, self._DataItems[key][dataKey]['t'][n-1].item())
        ret[dataKey] = self._DataItems[key][dataKey]['v'][n-1].item()
    ret['t'] = t
    return ret
