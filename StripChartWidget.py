#!/bin/python3
import colorsys
from typing import Dict
import pyqtgraph as pg
from pyqtgraph.Qt import QtGui
from PyQt5 import QtWidgets
from PyQt5.QtCore import QTimer

from enum import IntEnum
import DataManager as dm

class StripChartWidget(pg.PlotWidget):
  def __init__(self, dm: dm.DataManager, index: int, data: Dict, selected: Dict, details: Dict, parent=None, background='default', plotItem=None, **kargs):
    super().__init__(parent, background, plotItem, **kargs)

    self.setMenuEnabled(False)

    self._dm = dm
    self._data = data
    self._index = index
    self._selected = selected
    self._details = details

    self._curves = []

    self.exportDialog = None

    f = QtGui.QFont()
    f.setBold(True)

    self.setTitle(f"Graph {index+1}")
    self.setLabel('bottom', 'Time')
    self.setAxisItems({'bottom': pg.DateAxisItem()})
    # self.setLabel('left', yAxisLabel)
    self.setDownsampling(mode='peak')
    self.setClipToView(True)
    self._legend = self.addLegend(labelTextColor='w', brush=QtGui.QBrush(QtGui.QColor(0, 0, 0, 100)), font=f)
    self.getAxis('bottom').setPen('w')
    self.getAxis('bottom').setTextPen('w')
    self.getAxis('bottom').setTickFont(f)
    self.getAxis('bottom').label.setFont(f)
    self.getAxis('left').setPen('w')
    self.getAxis('left').setTextPen('w')
    self.getAxis('left').setTickFont(f)
    self.getAxis('left').label.setFont(f)

    self.showGrid(x=True, y=True)

    H_RED         = 0
    H_GREEN       = 120
    H_BLUE        = 240
    H_YELLOW      = 60
    H_CYAN        = 180
    H_MAGENTA     = 300
    H_ORANGE      = 30
    H_PURPLE      = 270
    H_SPRINGGREEN = 150 # don't use.  Not distinct enough
    H_ROYALBLUE   = 210   # don't use.  Not distinct enough
    H_DEEPPINK    = 330    # don't use.  Not distinct enough
    S_NORMAL   = 100
    S_LIGHT    = 50
    S_DARK     = 100
    S_DARKEST  = 100
    S_LIGHTEST = 25
    V_NORMAL   = 100
    V_LIGHT    = 100
    V_DARK     = 75
    V_DARKEST  = 50
    V_LIGHTEST = 100
    COLORS_H = [H_RED, H_GREEN, H_BLUE, H_YELLOW, H_CYAN, H_MAGENTA, H_ORANGE, H_PURPLE]
    COLORS_S = [S_NORMAL, S_LIGHT, S_DARK, S_DARKEST, S_LIGHTEST]
    COLORS_V = [V_NORMAL, V_LIGHT, V_DARK, V_DARKEST, V_LIGHTEST]
    self._COLORS = [ [ self._hsv2rgb(COLORS_H[i], COLORS_S[j], COLORS_V[j]) for j in range(len(COLORS_S)) ] for i in range(len(COLORS_H)) ]

    self._SEPARATOR = ': '

    self._PLOTWIDTH = 2
    self._PLOTWIDTH_HIGHLIGHT = 6
    self._timerUpdate = QTimer()
    self._timerUpdate.timeout.connect(self.update)
    # self._timerUpdate.start(1000)

  def contextMenuEvent(self, event):
    menu = QtWidgets.QMenu(self)
    actionAutoRangeXY = menu.addAction('Auto-Range X&Y')
    actionAutoScaleX = menu.addAction('Auto-Scale X')
    actionAutoScaleY = menu.addAction('Auto-Scale Y')
    actionExport     = menu.addAction('Export')
    res = menu.exec_(event.globalPos())
    if res == actionAutoRangeXY:
      self.enableAutoRange()
    if res == actionAutoScaleX:
      self.enableAutoRange(axis='x')
    if res == actionAutoScaleY:
      self.enableAutoRange(axis='y')
    if res == actionExport:
      if self.exportDialog is None:
        from pyqtgraph.GraphicsScene import exportDialog
        self.exportDialog = exportDialog.ExportDialog(self.scene())
    self.exportDialog.show(self)


  def _hsv2rgb(self, h, s, v):
    return tuple(round(i * 255) for i in colorsys.hsv_to_rgb(h/360, s/100, v/100))

  class Color(IntEnum):
    RED     = 0
    GREEN   = 1
    BLUE    = 2
    YELLOW  = 3
    CYAN    = 4
    MAGENTA = 5
    ORANGE  = 6
    PURPLE  = 7
    nCOLORS = 8

  class ColorShade(IntEnum):
    NORMAL      = 0
    LIGHT       = 1
    DARK        = 2
    DARKEST     = 3
    LIGHTEST    = 4
    nSHADES     = 5

  def makeCurveKey(self, dataKey: str, dataSubKey: str):
    return (dataKey if dataKey is not None else "") + self._SEPARATOR + (dataSubKey if dataSubKey is not None else "")

  def update(self):
    curveSets = {}
    for dataKey in self._data:
      for detailsKey in self._details:   # needed to preserve trace order
        if self._details[detailsKey]['graphable'] and self._data[dataKey].get('_'+detailsKey+'_graph', 0) & (self._index+1):
          if not dataKey in curveSets:
            curveSets[dataKey] = []
          curveSets[dataKey].append(detailsKey)

    colorSequential = (len(curveSets) == 1) or (len(curveSets) > self.Color.nCOLORS)
    iCurveSet = 0
    nCurves = 0
    for curveSetKey in curveSets:
      for i in range(len(curveSets[curveSetKey])):
        curveSetSubKey = curveSets[curveSetKey][i]
        curveKey = self.makeCurveKey(curveSetKey, curveSetSubKey)
        if colorSequential:
          color = self._COLORS[nCurves % self.Color.nCOLORS][(nCurves // self.Color.nCOLORS) % self.ColorShade.nSHADES]
        else:
          color = self._COLORS[iCurveSet][i % self.ColorShade.nSHADES]
        d = self._dm.getData(curveSetKey, curveSetSubKey)
        highlight = self._selected.get('key') == curveSetKey and self._selected.get('subkey') == curveSetSubKey
        if highlight:
          width = self._PLOTWIDTH_HIGHLIGHT
        else:
          width = self._PLOTWIDTH
        pen = pg.mkPen(pg.mkColor(color), width = width)
        desc = self._data[curveSetKey].get('desc')
        if desc is None or desc == '':
          desc = curveSetKey
        curveName = desc+': '+self._details[curveSetSubKey]['name']
        if nCurves == len(self._curves):
          self._curves.append(self.plot(d[0], d[1], pen=pen, name=curveName))
        else:
          self._curves[nCurves].setData(d[0], d[1], pen=pen, name=curveName)
        self._curves[nCurves].setZValue(int(highlight))
        label = self._legend.getLabel(self._curves[nCurves])
        label.setText(curveName)
        label.setAttr('justify', 'left')
         # self._legend.update()

        nCurves += 1
      iCurveSet += 1
    while nCurves <= len(self._curves)-1:
      self.removeItem(self._curves.pop())
    if nCurves:
      self.show()
    else:
      self.hide()
