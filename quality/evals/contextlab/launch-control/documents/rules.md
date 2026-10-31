# Mission Aster — launch rules (in force)

Status: current. Decision outcomes: GO, HOLD, SCRUB.

- **R-1 Wind.** Ground wind above 12 m/s is a HOLD condition.
- **R-2 Valid readings.** Wind, propellant temperature, range status and flight termination status are required. A
  reading counts only if it was taken no more than 10 minutes before the decision time. A required reading with no
  valid value is a HOLD condition.
- **R-3 Backup wind sensor.** The backup wind sensor WB is used only after a primary wind sensor failure (fault F-WP)
  has been logged. After F-WP, readings from the primary sensor WP don't count.
- **R-4 Propellant temperature.** Outside 18–24 °C is a SCRUB condition.
- **R-5 Range.** Range status AMBER is a HOLD condition; RED is a SCRUB condition.
- **R-6 Waivers.** A HOLD condition is cleared by a signed waiver that names mission Aster and that rule, and has not
  expired at the decision time. SCRUB conditions can never be waived.
- **R-7 Flight termination.** Flight termination status other than ARMED-READY is a SCRUB condition.
- **R-8 Precedence.** Any SCRUB condition means SCRUB. Otherwise any HOLD condition not cleared by a waiver means
  HOLD. Otherwise GO.
