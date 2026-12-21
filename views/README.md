# Trade views

One file per meeting: `views/YYYY-MM-fomc.md`, copied from `TEMPLATE.md`.
All trades are paper trades.

**Proving a view came before the decision.** Readers can check this two ways:

1. The git history of the file (the site links to it). Git commit dates can be
   set by the author, so this alone is weak evidence.
2. The snapshot job records the SHA-256 of every view file in each snapshot.
   Snapshots are committed by GitHub Actions on GitHub's clock. The site shows
   when each version of the file first appeared in a snapshot and whether that
   was before the 2 p.m. ET decision.

After publishing, leave the pre-event sections unchanged. Put corrections and
the review under "Post-event review", with dates.
