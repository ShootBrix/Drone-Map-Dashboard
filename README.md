# Drone Activity Map Dashboard

**All drone data in this project is simulated.** Coordinates are real locations, but the activity
itself is fabricated for this take-home exercise and must never be presented as real drone
operations.

## Assumptions & trade-offs

- **Filters are applied before the latest-per-drone reduction.** Filtering by `status=active`
  therefore returns each drone's most recent *active* position, rather than only drones whose
  current status is active. This keeps filters meaningful on time-series data; the alternative
  (filter after reduction) would make `status=landed` return almost nothing.
