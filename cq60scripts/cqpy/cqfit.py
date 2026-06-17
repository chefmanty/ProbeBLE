from . import cqlog
from typing import Tuple
from typing import List

# Finds the best fit line given a set of X,Y values
# - Parameters:
# - X: the voltage ranges [0.1, 0.3, 0.5, 0.8, 0.9, 1.2, 1.4]
# - Y: the input array of calibration values received from the Production Test firmware. These values are from the ADC on the probe. Array should have 8 elements.
# - Returns:
# The slope and intercept coefficients as a tuple.
def best_fit(X:List[float], Y:List[float]) -> Tuple[float, float]:
  if len(X) != len(Y) or len(X) == 0 or len(Y) == 0:
    cqlog.log("array lengths must match and be greater than zero. X: {0} Y: {1}".format(len(X), len(Y)))
    return 0, 0
  xbar = sum(X)/len(X)
  ybar = sum(Y)/len(Y)
  n = len(X) # or len(Y)
  numer = sum(xi*yi for xi,yi in zip(X, Y)) - n * xbar * ybar
  denum = sum(xi**2 for xi in X) - n * xbar**2
  if denum == 0 or numer == 0:
    cqlog.log('Denominator in slope calc is zero... failing')
    return 0, 0

  slope = numer / denum
  intercept = ybar - slope * xbar
  #cqlog.log('best fit line:\ny = {:.10f} + {:.10f}x'.format(intercept, slope))

  return slope, intercept
