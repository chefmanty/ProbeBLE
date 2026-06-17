from typing import Dict
from enum import Enum
import time
from datetime import datetime
from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtWidgets import QTableWidget, QTableWidgetItem, QAbstractItemView, QMenu, QAction, QHeaderView, QAbstractScrollArea
from PyQt5.QtGui import QColor, QColorConstants
from DataTypes import DataTypes



# rows = {
#   'time':   { 'name':"Update Time",   'type':DataTypes.Types.TIMEDELTA, 'graphable': False, 'editable': False},
#   'desc':   { 'name':"Description",   'type':DataTypes.Types.STRING, 'graphable': False, 'editable': True},
#   'name':   { 'name':"Name",          'type':DataTypes.Types.STRING, 'graphable': False, 'editable': False},
#   'rssi':   { 'name':"RSSI",          'type':DataTypes.Types.INTEGER, 'graphable': True, 'editable': False},
#   'int_t':  { 'name':"Food Temp",     'type':DataTypes.Types.TEMP, 'graphable': True, 'editable': False},
#   'amb_t':  { 'name':"Ambient Temp",  'type':DataTypes.Types.TEMP, 'graphable': True, 'editable': False},
#   'tip1_t': { 'name':"Tip1 Temp",     'type':DataTypes.Types.TEMP, 'graphable': True, 'editable': False},
#   'tip2_t': { 'name':"Tip2 Temp",     'type':DataTypes.Types.TEMP, 'graphable': True, 'editable': False},
#   'tip3_t': { 'name':"Tip3 Temp",     'type':DataTypes.Types.TEMP, 'graphable': True, 'editable': False},
#   'tip4_t': { 'name':"Surface Temp",  'type':DataTypes.Types.TEMP, 'graphable': True, 'editable': False},
#   'ext1_t': { 'name':"External Temp", 'type':DataTypes.Types.TEMP, 'graphable': True, 'editable': False},
# }
# data = {
#   '11:22:33:44:55:66': { 'name':"Probe #1", 'rssi':-47, 'time':123.321, 'amb_t': 320.4, 'int_t': 43.1, 'tip1_t':43.1, 'tip2_t':44.0, 'tip3_t':46.3, 'tip4_t':57.9, 'ext1_t':320.4 },
#   '01:23:45:67:90:01': { 'name':"Probe #2", 'rssi':-47, 'time':124.321, 'amb_t': None,  'int_t': None, 'tip1_t':None, 'tip2_t':None, 'tip3_t':None, 'tip4_t':None, 'ext1_t':None },
# }
class DataDetailsTableWidget(QTableWidget):
  def __init__(self, rows: Dict, data: Dict, selected: Dict, parent=None, **kargs):
    super().__init__(len(rows), 4, parent, **kargs)

    self._rows = rows
    self._data = data
    self._selected = selected
    self._lastSelectedKey = None

    self.setSortingEnabled(False)
    # self.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
    self.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
    self.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
    # self.setContextMenuPolicy(Qt.CustomContextMenu)
    # self.customContextMenuRequested.connect(self._onOpenContextMenu)
    self.setSizeAdjustPolicy(QAbstractScrollArea.AdjustToContents)
    self.setHorizontalHeaderLabels([self._selected.get('key', ""), 'Value', 'Graph 1', 'Graph 2'])
    self.resizeColumnsToContents()
    self.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
    # self.horizontalHeader().setStretchLastSection(False)
    header_font = self.horizontalHeader().font()
    header_font.setBold(True)
    self.horizontalHeader().setFont(header_font)
    self.verticalHeader().setVisible(False)

    for row in range(len(rows)):
      item = QTableWidgetItem()
      rkey = list(self._rows.keys())[row]
      item.setText(self._rows[rkey]['name'])
      item.setFlags(item.flags() & ~Qt.ItemIsEditable)
      self.setItem(row, 0, item)

      item = QTableWidgetItem()
      if self._rows[rkey].get('editable', False):
        item.setFlags(item.flags() | Qt.ItemIsEditable)
      else:
        item.setFlags(item.flags() & ~Qt.ItemIsEditable)
      t = self._rows[rkey]['type']
      if t == DataTypes.Types.CHECKBOX:
        item.setFlags((item.flags() & ~Qt.ItemIsEditable) | Qt.ItemIsUserCheckable)
      self.setItem(row, 1, item)

      item = QTableWidgetItem()
      if self._rows[rkey]['graphable']:
        item.setFlags(item.flags() | Qt.ItemIsUserCheckable)
        item.setCheckState(Qt.Unchecked)
      item.setFlags(item.flags() & ~Qt.ItemIsEditable)
      item.setTextAlignment(Qt.AlignCenter)
      self.setItem(row, 2, item)

      item = QTableWidgetItem()
      if self._rows[rkey]['graphable']:
        item.setFlags(item.flags() | Qt.ItemIsUserCheckable)
        item.setCheckState(Qt.Unchecked)
      item.setFlags(item.flags() & ~Qt.ItemIsEditable)
      item.setTextAlignment(Qt.AlignCenter)
      self.setItem(row, 3, item)

    self.resizeRowsToContents()
    self.cellChanged.connect(self._onCellChanged)
    self.currentCellChanged.connect(self._onCurrentCellChanged)

    self._timerUpdate = QTimer()
    self._timerUpdate.timeout.connect(self.update)
    self._timerUpdate.start(1000)

  def _onCurrentCellChanged(self, newRow, newCol, prevRow, prevCol):
    if newRow < 0 or self.item(newRow, 0) is None:
      self._selected['subkey'] = None
    else:
      self._selected['subkey'] = list(self._rows.keys())[newRow]

  def _onCellChanged(self, row, col):
    rkey = list(self._rows.keys())[row]
    if col == 1 and self._rows[rkey].get('editable', False):
      self._data[self._selected['key']][rkey] =  DataTypes.get(self._rows[rkey]['type'], self.item(row, col))
    if (col < 2):
      return
    g1 = self.item(row, 2).checkState() == Qt.Checked
    g2 = self.item(row, 3).checkState() == Qt.Checked
    gkey = f"_{rkey}_graph"
    g = (1 if g1 else 0) + (2 if g2 else 0)
    self._data[self._selected['key']][gkey] = g

  def update(self):
    self.blockSignals(True)
    key = self._selected['key']
    if key != self._lastSelectedKey:
      self.clearSelection()
    self._lastSelectedKey = key
    if key is None:
      for row in range(len(self._rows)):
        subkey = list(self._rows.keys())[row]
        item = self.item(row, 1)
        DataTypes.set(self._rows[subkey]['type'], item, None)
        item.setBackground(QColor(QColorConstants.LightGray))
        item.setForeground(QColor(QColorConstants.DarkGray))
        if self._rows[subkey]['graphable']:
          item = self.item(row, 2)
          item.setCheckState(Qt.Unchecked)
          item.setBackground(QColor(QColorConstants.LightGray))
          item.setForeground(QColor(QColorConstants.DarkGray))
          item = self.item(row, 3)
          item.setCheckState(Qt.Unchecked)
          item.setBackground(QColor(QColorConstants.LightGray))
          item.setForeground(QColor(QColorConstants.DarkGray))
    else:
      for row in range(len(self._rows)):
        subkey = list(self._rows.keys())[row]
        item = self.item(row, 1)
        t = self._rows[subkey]['type']
        v = self._data[key].get(subkey, None)
        DataTypes.set(t, item, v)
        if self._data[key].get('_hidden', False):
          item.setBackground(QColor(QColorConstants.LightGray))
          item.setForeground(QColor(QColorConstants.DarkGray))
        else:
          item.setBackground(QColor(QColorConstants.White))
          item.setForeground(QColor(QColorConstants.Black))
        if t == DataTypes.Types.TIMEDELTA:
          if v is not None:
            dt = datetime.fromtimestamp(time.time())-datetime.fromtimestamp(v)
            if dt.seconds > 10:
              item.setForeground(QColor(QColorConstants.Red))
        graphable = self._rows[subkey]['graphable']
        if graphable:
          gkey = f"_{subkey}_graph"
          g = self._data[key].get(gkey, 0)
          item = self.item(row, 2)
          item.setCheckState(Qt.Checked if g==1 or g==3 else Qt.Unchecked)
          item.setBackground(QColor(QColorConstants.White))
          item.setForeground(QColor(QColorConstants.Black))
          item = self.item(row, 3)
          item.setCheckState(Qt.Checked if g==2 or g==3 else Qt.Unchecked)
          item.setBackground(QColor(QColorConstants.White))
          item.setForeground(QColor(QColorConstants.Black))

    self.blockSignals(False)

    if (self.currentRow() is None or self.currentRow() < 0) and self.rowCount():
      self.setCurrentCell(0,0)
