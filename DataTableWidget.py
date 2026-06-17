import time
from datetime import datetime
from typing import Dict

from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtWidgets import QTableWidget, QTableWidgetItem, QAbstractItemView, QMenu, QAction, QHeaderView, QAbstractScrollArea
from PyQt5.QtGui import QColor, QColorConstants

from DataTypes import DataTypes

# cols = { 'mac':   { 'name':"MAC",         'rdonly':True,  'type':DataTypes.Types.STRING},
#          'name':  { 'name':"Name",        'rdonly':False, 'type':DataTypes.Types.STRING},
#          'rssi':  { 'name':"RSSI",        'rdonly':True,  'type':DataTypes.Types.INTEGER}
#          'time':  { 'name':"Update Time", 'rdonly':True,  'type':DataTypes.Types.TIMEDELTA},
# }
# data = { '11:22:33:44:55:66': { 'name':"Probe #1", 'rssi':-47, 'time':123.321, 'amb_t': 320.4, 'int_t': 43.1, 'tip1_t':43.1, 'tip2_t':44.0, 'tip3_t':46.3, 'tip4_t':57.9, 'ext1_t':320.4 },
#          '01:23:45:67:90:01': { 'name':"Probe #2", 'rssi':-47, 'time':124.321, 'amb_t': None,  'int_t': None, 'tip1_t':None, 'tip2_t':None, 'tip3_t':None, 'tip4_t':None, 'ext1_t':None }
# }
class DataTableWidget(QTableWidget):
  def __init__(self, cols: Dict, data: Dict, selected: Dict, parent=None, **kargs):
    super().__init__(len(cols), 0, parent, **kargs)

    self._cols = cols
    self._data = data
    self._selected = selected
    self._selected['key'] = None
    self._selected['subkey'] = None

    self._showHidden = False

    self.setSortingEnabled(True)
    self.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
    self.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
    self.setContextMenuPolicy(Qt.CustomContextMenu)
    self.customContextMenuRequested.connect(self._onOpenContextMenu)
    self.setSizeAdjustPolicy(QAbstractScrollArea.AdjustToContents)

    colLabels = []

    for key in self._cols:
      colLabels.append(self._cols[key]['name'])
    self.setColumnCount(len(self._cols))
    self.setHorizontalHeaderLabels(colLabels)
    self.resizeColumnsToContents()
    self.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
    # self.horizontalHeader().setStretchLastSection(True)
    self.verticalHeader().setVisible(False)

    self.cellChanged.connect(self._onCellChanged)
    self.currentCellChanged.connect(self._onCurrentCellChanged)

    self._timerUpdate = QTimer()
    self._timerUpdate.timeout.connect(self.update)
    self._timerUpdate.start(1000)

  def _onOpenContextMenu(self, position):
    menu = QMenu(self)
    item = self.itemAt(position)

    if item:
      row = item.row()
      key = self.item(row, 0).text()

      if self._keyLog(key):
        t = "Stop Logging"
      else:
        t = "Start Logging"
      menuItemLog = QAction(t, self)
      menuItemLog.triggered.connect(lambda: self._onLogItem(row))
      menu.addAction(menuItemLog)

      if self._keyHidden(key):
        t = "Unhide"
      else:
        t = "Hide"
      menuItemHide = QAction(t, self)
      menuItemHide.triggered.connect(lambda: self._onHideItem(row))
      menu.addAction(menuItemHide)

      if self._showHidden:
        t = "Hide Hidden"
      else:
        t = "Show Hidden"
      menuItemShowHidden = QAction(t, self)
      menuItemShowHidden.triggered.connect(lambda: self._onShowHidden())
      menu.addAction(menuItemShowHidden)
      menu.exec_(self.viewport().mapToGlobal(position))

  def _onLogItem(self, row):
    key = self.item(row, 0).text()
    self._data[key]['_log'] = not self._keyLog(key)
    self.update()


  def _onHideItem(self, row):
    key = self.item(row, 0).text()
    self._data[key]['_hidden'] = not self._keyHidden(key)
    self.update()

  def _onShowHidden(self):
    self._showHidden ^= True
    self.update()

  def _onCellChanged(self, row, col):
    item = self.item(row, col)
    key = self.item(row, 0).text()
    ckey = list(self._cols.keys())[col]
    c = self._cols[ckey]
    if not c['rdonly']:
      self._data[key][ckey] = DataTypes.get(c['type'], item)

  def _onCurrentCellChanged(self, newRow, newCol, prevRow, prevCol):
    if newRow < 0 or self.item(newRow, 0) is None:
      newKey = None
    else:
      newKey = self.item(newRow, 0).text()
    if self._selected['key'] != newKey:
      self._selected['key'] = newKey
      self._selected['subkey'] = None

  def _keyLog(self, key:str):
    return self._data[key].get('_log', False)

  def _keyHidden(self, key:str):
    return self._data[key].get('_hidden', False)

  def findRow(self, key:str):
    for row in range(self.rowCount()):
      item = self.item(row, 0);
      if item is not None and item.text() == key:
        return row
    return None

  def update(self):
    self.blockSignals(True)
    wasSorting = self.isSortingEnabled()
    self.setSortingEnabled(False)  # keep row indices stable; auto-resort mid-update duplicates/drops rows
    # remove and deleted or hidden rows
    for row in range(self.rowCount()-1, -1, -1):  # reverse order to allow deletions
      item = self.item(row, 0)
      if item is None:
        self.removeRow(row)
        continue
      key = item.text()
      if key not in self._data:
        self.removeRow(row)
      elif self._showHidden == False and self._keyHidden(key):
        self.removeRow(row)
    for key in list(self._data):  # snapshot keys; the BLE thread may add devices mid-update
      if self._showHidden == False and self._keyHidden(key):
        # skip hidden unless show hidden turned on
        continue
      row = self.findRow(key)
      if row is None:
        row = self.rowCount()
        self.insertRow(row)
        for col in range(len(self._cols)):
          t = self._cols[list(self._cols.keys())[col]]['type']
          item = QTableWidgetItem()
          if t == DataTypes.Types.CHECKBOX:
            item.setFlags(item.flags() | Qt.ItemIsUserCheckable | Qt.ItemIsEnabled)
          if col == 0:
            item.setText(key)
          if self._cols[list(self._cols.keys())[col]]['rdonly']:
            item.setFlags(item.flags() & ~Qt.ItemIsEditable)
          else:
            item.setFlags(item.flags() | Qt.ItemIsEditable)
          self.setItem(row, col, item)
      for col in range(len(self._cols)):
        keyCol = list(self._cols.keys())[col]
        c = self._cols[keyCol]
        item = self.item(row, col)
        if item is None:
          continue
        itemFont = item.font()
        itemFont.setBold(self._keyLog(key))
        item.setFont(itemFont)
        if self._keyHidden(key):
          item.setBackground(QColor(QColorConstants.LightGray))
          item.setForeground(QColor(QColorConstants.DarkGray))
        else:
          item.setBackground(QColor(QColorConstants.White))
          item.setForeground(QColor(QColorConstants.Black))
        v = None
        if col == 0:
          v = key
        elif keyCol in self._data[key]:
          v = self._data[key][keyCol]
        DataTypes.set(c['type'], item, v)
        if c['type'] == DataTypes.Types.TIMEDELTA:
          if v is not None:
            dt = datetime.fromtimestamp(time.time())-datetime.fromtimestamp(v)
            if dt.seconds > 10:
              item.setForeground(QColor(QColorConstants.Red))

    self.setSortingEnabled(wasSorting)
    self.blockSignals(False)
    self.resizeRowsToContents()

    if (self.currentRow() is None or self.currentRow() < 0) and self.rowCount():
      self.setCurrentCell(0,0)
