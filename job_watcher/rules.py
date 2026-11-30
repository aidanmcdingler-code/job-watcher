"""The title rule that decides whether a posting is in my role.

Role: financial analyst (including FP&A, strategic finance, treasury,
credit, and investment analysts).

A title is in the role when either:
  1. it says "analyst" and also names a finance area
     (financial, finance, FP&A, treasury, credit, investment, accounting,
     valuation, or capital markets), or
  2. it names FP&A or financial planning and is not a manager, director,
     head, or vice president role.
In both cases a title is left out when it is really a compliance, IT, or
procurement job: it mentions financial crimes, fraud, systems, or sourcing.
"""

import re

FINANCE_WORDS = re.compile(
    r"\b(financial|finance|fp&a|fp & a|fpa|treasury|credit|investment|investments|"
    r"accounting|valuation|capital markets)\b"
)
ANALYST = re.compile(r"\banalysts?\b")
FPA = re.compile(r"\b(fp&a|fp & a|fpa|financial planning)\b")
TOO_SENIOR = re.compile(r"\b(manager|director|head|vice president|vp)\b")
NOT_FINANCE = re.compile(r"\b(financial crimes?|fraud|systems|sourcing)\b")


def in_role(title):
    t = (title or "").lower()
    if NOT_FINANCE.search(t):
        return False
    if ANALYST.search(t) and FINANCE_WORDS.search(t):
        return True
    if FPA.search(t) and not TOO_SENIOR.search(t):
        return True
    return False
