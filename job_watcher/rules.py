"""The title rule that decides whether a posting is in my role.

Role: financial analyst.

A title is in the role when it says "analyst" (or "analysts") and also
"financial" or "finance". A title is left out when it is really a
compliance, IT, or procurement job that happens to use a finance word:
it mentions financial crimes, fraud, systems, or sourcing.

Other analyst roles (FP&A, credit, treasury, investment banking, data)
are not part of this role unless the title also says financial or finance.
"""

import re

ANALYST = re.compile(r"\banalysts?\b")
FINANCE = re.compile(r"\b(financial|finance)\b")
NOT_FINANCE = re.compile(r"\b(financial crimes?|fraud|systems|sourcing)\b")


def in_role(title):
    t = (title or "").lower()
    if NOT_FINANCE.search(t):
        return False
    return bool(ANALYST.search(t) and FINANCE.search(t))
