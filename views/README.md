# Trade views

One file per meeting: `views/YYYY-MM-fomc.md`, copied from `TEMPLATE.md`.
All trades are paper trades.

**Evidence that a view came before the decision.** This supports the timing of
a view; it does not prove it. Readers can check two things, and the site links
both:

1. The commit that added or changed the file. Commit dates can be set by the
   author, so this alone is weak evidence.
2. The snapshot job records the SHA-256 of every view file in each snapshot.
   Snapshots are taken by GitHub Actions on GitHub's clock, and each snapshot
   links its workflow run. The site shows when each version of the file first
   appeared in a snapshot and whether that was before the 2 p.m. ET decision.
   A delayed or skipped run moves that time later, never earlier.

After publishing, leave the pre-event sections unchanged. Put corrections and
the review under "Post-event review", with dates.
