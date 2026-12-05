import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from datetime import date
from decimal import Decimal as D
from bondengine import TermSheet, DayCount, BusinessDayConvention

def ts(coupon="0.06", f=2, dc=DayCount.THIRTY_360_BOND, issue=date(2022, 1, 15),
       mat=date(2028, 1, 15), **kw):
    return TermSheet("T", D(coupon), f, dc, issue, mat, **kw)
