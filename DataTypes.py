from enum import IntEnum
import time
from datetime import datetime
from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import QTableWidgetItem

class DataTypes():
  class Types(IntEnum):
    STRING          = 0
    BOOL            = 1
    CHECKBOX        = 1
    TIMEDELTA       = 2
    INTEGER         = 3
    FLOAT1          = 4  # X.X
    FLOAT2          = 5  # X.XX
    FLOAT3          = 6  # X.XXX
    FLOAT4          = 7  # X.XXXX
    FLOAT5          = 8  # X.XXXXX
    FLOAT6          = 9  # X.XXXXXX
    TEMP            = 10
    TIMESTAMP       = 11
    TIMESTAMP_10THS = 12

  def parse(type: Types, s: str) -> any:
    match type:
      case DataTypes.Types.BOOL:
        if s.lower() in ['true', '1', 't', 'y', 'yes', 'on']:
          return True
        if s.lower() in ['', 'false', '0', 'f', 'n', 'no', 'off']:
          return False
        return int(s) != 0
      case DataTypes.Types.STRING:
        return s
      case DataTypes.Types.Integer:
        return int(s)
      case DataTypes.Types.FLOAT1 | DataTypes.Types.FLOAT2 | DataTypes.Types.FLOAT3 | DataTypes.Types.FLOAT4 | DataTypes.Types.FLOAT5 | DataTypes.Types.FLOAT6:
        return float(s)
      case DataTypes.Types.TEMP:
        t = s
        #i = t.find("°C")
        #if i > 0:
        #    t = t[0:i]
        return float(t)

  def get(type: Types, item: QTableWidgetItem):
    match type:
      case DataTypes.Types.CHECKBOX:
        return (item.checkState() == Qt.Checked)
      case DataTypes.Types.STRING:
        return item.text()
      case _:
        return DataTypes.parse(type, item.text())

  def format(type: Types, v: any, default: str = "") -> str:
    match type:
      case DataTypes.Types.BOOL:
        if v is None:
          return default
        return str(bool(v))
      case DataTypes.Types.STRING:
        return v if v is not None else default
      case DataTypes.Types.INTEGER:
        return str(v) if v is not None else default
      case DataTypes.Types.FLOAT1:
        return f"{float(v):.1f}" if v is not None else default
      case DataTypes.Types.FLOAT2:
        return f"{float(v):.2f}" if v is not None else default
      case DataTypes.Types.FLOAT3:
        return f"{float(v):.3f}" if v is not None else default
      case DataTypes.Types.FLOAT4:
        return f"{float(v):.4f}" if v is not None else default
      case DataTypes.Types.FLOAT5:
        return f"{float(v):.5f}" if v is not None else default
      case DataTypes.Types.FLOAT6:
        return f"{float(v):.6f}" if v is not None else default
      case DataTypes.Types.TEMP:
        # return f"{float(v):.1f}°C" if v is not None else default
        return f"{float(v):.1f}" if v is not None else default
      case DataTypes.Types.TIMEDELTA:
        if v is None:
          return default
        dt = datetime.fromtimestamp(time.time())-datetime.fromtimestamp(v)
        h = dt.seconds // 3600
        m = (dt.seconds % 3600) // 60
        s = dt.seconds % 60
        return f"{h:02d}:{m:02d}:{s:02d}"
      case DataTypes.Types.TIMESTAMP:
        if v is None:
          return default
        return datetime.fromtimestamp(time).strftime("%m/%d/%Y %H:%M:%S")
      case DataTypes.Types.TIMESTAMP_10THS:
        if v is None:
          return default
        t = int(v*10)/10   # time in 1/10s of seconds
        return datetime.fromtimestamp(t).strftime("%m/%d/%Y %H:%M:%S") + "." + str(int((t-int(t))*10+0.5))

  def set(type: Types, item:QTableWidgetItem, v):
    match type:
      case DataTypes.Types.CHECKBOX:
        if v is None:
          item.setCheckState(Qt.Unchecked)
          item.setFlags(item.flags() & ~Qt.ItemIsEnabled)
        else:
          item.setCheckState(Qt.Checked if bool(v) else Qt.Unchecked)
          item.setFlags(item.flags() | Qt.ItemIsEnabled)
      case _:
        item.setText(DataTypes.format(type, v))

