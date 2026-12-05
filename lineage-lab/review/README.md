1. Open lineage-standalone.html and go to the tab "4. Review matches"; press Confirm or Reject on each match.
2. Open the panel "Save decisions for the next build" on that tab and press Copy.
3. Paste the copied text into review/decisions.csv, replacing its contents (the header row is included in the copy).
4. Run `python3 -I build.py` again; confirmed matches become links and rejected ones are dropped.
5. Decisions stay in the browser until then, but only on that computer, so copy them before switching machines.
