# Slice 24: import complete sets of ERP files, or nothing

Status: Done

## Goal

An import that was partly wrong, incomplete or out of step could make a job show as ready when it was not. The tool now takes one complete set of ERP files at a time. If anything in the set is wrong, nothing changes and the message says what to fix. All data is synthetic.

## In scope

- What a set of files must contain, and what refuses it.
- What happens to records that are no longer in the files.
- Number rules, and `none` in place of a blank limit or rating.
- The time of the last successful import, on every screen.

## Out of scope

- An approval that no longer matches the part on its line (D-173, D-174), which is the next slice.
- The capacity and hours-worked files (Slice 22).
- Recording imports in the audit trail.

## Rules

1. **A complete set.** A folder holds one file for each of the ten entities, as CSV or JSON. A missing file, or two files for one entity, refuses the import (D-181).
2. **All or nothing.** One wrong row in any file refuses the whole set, and the last good data stays. The message names the file, row and reason for every wrong row. A file whose rows refer to a file with wrong rows is not checked until that one is right, and the message says so (D-175, D-181, D-192).
3. **Headings.** A CSV file without headings, or without a required column, is refused, and the message names the column (D-179, D-184, D-185).
4. **No rows.** A file with no rows means there are none today. An empty jobs, components or stock file refuses the import (D-183, D-184).
5. **No longer in the files.** A record that is not in the set is no longer used, and the import names it. A dropped job leaves the board and claims no parts. A dropped purchase-order line is closed. A part missing from the stock file has none on hand. Records that substitutions or delivery updates point to are kept, and are used again if the ERP sends them again. If a row in the set names a record that is not in the set, that row is wrong (D-175, D-190, D-191).
6. **Requests on dropped lines.** A substitution request on a line that is no longer in the files is not listed and cannot be opened or decided. It comes back with the line (D-193).
7. **Numbers.** `quantity_required`, `quantity_received` and routing `hours` are more than 0. `quantity_issued`, `quantity_on_hand` and `quantity_open` are 0 or more (D-176, D-178).
8. **`none`, not blank.** `envelope_max_voltage_v`, `envelope_max_sccr_a` and `interrupting_rating_a` are each a whole number or the word `none`. A blank is refused (D-179, D-186). A UL 891 family with `none` still needs review under R-05 (D-180).
9. **Never a mix.** Each answer from the server comes from one import, never partly from the one before (D-181).
10. **Last import.** Every screen shows when the last successful import was, including the full-screen board. A refused import does not change it (D-181, D-194).

## Cases

1. A complete set loads. Loading it again reports every record unchanged. CSV and JSON give the same result.
2. A set with two files missing is refused, naming both. So is a set with two files for one entity, and a folder that does not exist.
3. A CSV file with no headings, one without a required column, and a JSON file that is not a list are each refused by name.
4. With good data stored, a set with one wrong row in the last file is refused and every stored record is unchanged. Wrong rows in two unrelated files are both named. A file that depends on a wrong one is reported as not checked.
5. J-1 has an approved substitution. A set without J-1 is accepted and names J-1. J-1 is not on the board, claims no parts, and has no page. Its substitution and audit records are still stored. A later set with J-1 brings back the job and its approved substitution.
6. A purchase-order line left out no longer supplies parts. A part left out of stock has none on hand. An alternate left out is no longer approved.
7. A set without J-1 whose bill of materials still names J-1 is refused.
8. Headings and no rows: accepted for the seven other files, refused for jobs, components and stock. The same for an empty JSON list.
9. Each column in rule 7 at -1, 0 and 1: refused or accepted as the rule says.
10. Each column in rule 8 with a blank is refused, naming the column and row; with `none` it is accepted. A UL 891 family with `none` gives needs review.
11. The last import time is empty before any import, set by a good one, and unchanged by a refused one. The screens show it, including the full-screen board.
12. A request that is reading while an import finishes gets one import's data throughout.
13. A substitution request on a dropped line is not listed, and opening or deciding it gives 404 with a plain reason.
14. Approved substitution to a part that is no longer in the files: the shortage list still loads and shows the part as short.
15. The import-file contract states every rule above, and the seed data loads with no change to any verdict.

## Definition of done

The cases pass as tests, with the full server and front-end test suites, linters, type check, schema and import contract checks, the browser walk-through and the demonstration check. The import time has been looked at in the running app.
