# Decision procedure (follow it in order)

1. Find the snapshot the question names. Ignore every other snapshot.
2. Validate each required reading (R-2): taken at most 10 minutes before 14:32, and from the right sensor (R-3: after
   F-WP, use WB and ignore WP). A missing or stale required reading is a HOLD condition under R-2.
3. Check the SCRUB conditions: R-4 propellant temperature, R-5 range RED, R-7 flight termination.
4. Check the HOLD conditions: R-1 wind, R-2 invalid readings, R-5 range AMBER.
5. For each HOLD condition, look for a waiver (R-6): mission Aster, the same rule, signed, and valid until after
   14:32. A waiver never clears a SCRUB condition.
6. Apply R-8: any SCRUB → SCRUB; else any uncleared HOLD → HOLD; else GO.
7. List every blocking condition (each SCRUB condition and each uncleared HOLD condition) with its rule id. GO has none.
8. Quote the snapshot line and the rule you relied on, from the documents, exactly.
