# Worked examples (not test cases)

**Example A.** Snapshot: wind 13 m/s at 14:29, everything else valid and nominal, and a signed waiver for Aster R-1
valid until 15:00. Wind is a HOLD condition (R-1), the waiver clears it (R-6), nothing else blocks: **GO**, no blocking
conditions.

**Example B.** Snapshot: range RED at 14:30, everything else nominal. RED is a SCRUB condition (R-5) and can't be
waived: **SCRUB**, blocking R-5.
