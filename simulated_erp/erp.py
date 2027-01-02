"""The simulated ERP: the shop's records, and the only things that can happen to them (Slice 26).

This stands in for a separate system. It knows nothing about the Release Gate tool and imports none
of its code: the two share only the files described in docs/import_format.md. Each thing that can
happen in the shop is one method, so that screens could call the same methods later (D-215).
It refuses anything that could not happen in a real shop, such as issuing a part that is not on the
shelf. All data is synthetic.
"""

import csv
import datetime
from collections import defaultdict
from dataclasses import dataclass, field
from decimal import Decimal
from pathlib import Path

DAY = datetime.timedelta(days=1)
ZERO = Decimal(0)
FILES = (
    "families", "components", "jobs", "revisions", "bom_lines", "routing_steps", "stock",
    "po_lines", "receipts", "alternates", "capacity", "hours_worked",
)
LAST_DAY = "last_simulated_day.txt"


class Impossible(Exception):
    """Something that could not happen in a real shop. The message says what."""


@dataclass
class Problems:
    """What goes wrong, and when. Nothing goes wrong unless it is named here (D-217)."""

    # {(PO number, line number): [(day, quantity)]}, in place of arriving in full as promised
    deliveries: dict = field(default_factory=dict)
    # {(PO number, line number)}, verified on the day they arrive (D-220)
    verified_same_day: set = field(default_factory=set)
    # {(job number, step number): hours the step takes beyond its routing hours}
    extra_hours: dict = field(default_factory=dict)
    # {job number: the day someone releases it, whatever its verdict} (D-216)
    released_by_mistake: dict = field(default_factory=dict)


def _date(text):
    return datetime.date.fromisoformat(text) if text else None


def _text(number):
    """2.000 -> 2, 2.50 -> 2.5."""
    return f"{number.normalize():f}"


class Erp:
    def __init__(self, files, last_day, problems=None):
        """files: {name: (columns, rows)}, as read from a folder. last_day: the last day that is
        over, so the next one to happen is the day after."""
        self._files = files
        self.last_day = last_day
        self.problems = problems or Problems()
        self.jobs = {row["job_number"]: row for row in self.rows("jobs")}
        self.stock = {row["part"]: row for row in self.rows("stock")}
        self._worked_today = defaultdict(lambda: ZERO)  # work center: hours

    @classmethod
    def read(cls, folder, last_day=None, problems=None):
        """Start from a complete set of files. last_day is needed unless this program wrote
        them."""
        folder = Path(folder)
        files = {}
        for name in FILES:
            with open(folder / f"{name}.csv", newline="", encoding="utf-8-sig") as f:
                reader = csv.DictReader(f)
                files[name] = (list(reader.fieldnames), list(reader))
        if last_day is None:
            last_day = _date((folder / LAST_DAY).read_text(encoding="utf-8").strip())
        return cls(files, last_day, problems)

    def write(self, folder):
        """Export a complete set of files."""
        folder = Path(folder)
        folder.mkdir(parents=True, exist_ok=True)
        for name, (columns, rows) in self._files.items():
            with open(folder / f"{name}.csv", "w", newline="", encoding="utf-8") as f:
                writer = csv.DictWriter(f, fieldnames=columns)
                writer.writeheader()
                writer.writerows(rows)
        (folder / LAST_DAY).write_text(f"{self.last_day}\n", encoding="utf-8")

    def rows(self, name):
        return self._files[name][1]

    # What the records say

    def on_hand(self, part):
        return Decimal(self.stock[part]["quantity_on_hand"]) if part in self.stock else ZERO

    def status(self, job_number):
        return self.jobs[job_number]["status"]

    def _of_job(self, name, job_number):
        revision = self.jobs[job_number]["revision"]
        return [
            row for row in self.rows(name)
            if row["job"] == job_number and row["revision"] == revision
        ]

    def still_to_issue(self, job_number):
        """{part: quantity} that the job needs and has not been issued."""
        missing = defaultdict(lambda: ZERO)
        for line in self._of_job("bom_lines", job_number):
            left = Decimal(line["quantity_required"]) - Decimal(line["quantity_issued"] or 0)
            if left > 0:
                missing[line["part"]] += left
        return dict(missing)

    def steps(self, job_number):
        found = self._of_job("routing_steps", job_number)
        return sorted(found, key=lambda step: int(step["sequence"]))

    def _hours_rows(self, job_number, sequence):
        return [
            row for row in self._of_job("hours_worked", job_number)
            if int(row["sequence"]) == sequence
        ]

    def hours_worked(self, job_number, sequence):
        return sum(
            (Decimal(row["hours_worked"]) for row in self._hours_rows(job_number, sequence)), ZERO
        )

    def finished(self, job_number, sequence):
        rows = self._hours_rows(job_number, sequence)
        return bool(rows) and max(rows, key=lambda row: row["work_date"])["step_finished"] == "yes"

    def hours_available(self, work_center, day):
        """People times hours on that day, by the rules of the capacity file."""
        weekend = day.weekday() >= 5
        standing, found = None, None
        for row in self.rows("capacity"):
            first, last = _date(row["first_day"]), _date(row["last_day"])
            if row["work_center"] != work_center or day < first or (last and day > last):
                continue
            dates = [first + DAY * n for n in range((last - first).days + 1)] if last else []
            weekend_only = bool(dates) and all(date.weekday() >= 5 for date in dates)
            if weekend and not weekend_only:
                continue
            if last:
                found = row
            elif standing is None or first > _date(standing["first_day"]):
                standing = row
        row = found or standing
        return int(row["people"]) * Decimal(row["hours_per_person"]) if row else ZERO

    def open_on(self, day):
        centers = {row["work_center"] for row in self.rows("capacity")}
        return any(self.hours_available(center, day) for center in centers)

    # What can happen

    def start_day(self, day):
        """Before work: verify what arrived on earlier days, take in any delivery that is verified
        today, and issue parts that released jobs are still waiting for."""
        if day <= self.last_day:
            raise Impossible(f"{day} is over. The last day was {self.last_day}.")
        self._worked_today.clear()
        for receipt in self.rows("receipts"):
            # A receipt already waiting when the simulation starts waits one day too.
            if receipt["verification"] == "pending" and _date(receipt["received_date"]) < day:
                self.verify(receipt)
        self._receive_due(day, same_day=True)
        for job_number in self._released():
            self.issue(job_number)

    def end_day(self, day):
        """After work: take in the day's other deliveries, to be verified the next working day."""
        self._receive_due(day, same_day=False)
        self.last_day = day

    def _released(self):
        """Released jobs, most urgent first."""
        released = [row for row in self.jobs.values() if row["status"] == "released"]
        released.sort(key=lambda r: (int(r["priority"]), r["promised_ship_date"], r["job_number"]))
        return [row["job_number"] for row in released]

    def _receive_due(self, day, same_day):
        for line in self.rows("po_lines"):
            key = line["po_number"], int(line["line_number"])
            if (key in self.problems.verified_same_day) != same_day:
                continue
            promised = _date(line["promised_date"])
            planned = self.problems.deliveries.get(key)
            if planned is None:
                planned = [(promised, Decimal(line["quantity_open"]))] if promised else []
            for due, quantity in planned:
                # Nothing is delivered on a closed day, so it comes on the next open one.
                if self.last_day < due <= day and quantity > 0:
                    receipt = self.receive(line, Decimal(quantity), day)
                    if same_day:
                        self.verify(receipt)

    def receive(self, line, quantity, day):
        """A delivery arrives: the supplier owes less, and a receipt waits for verification."""
        owed = Decimal(line["quantity_open"])
        name = f"{line['po_number']} line {line['line_number']}"
        if quantity > owed:
            raise Impossible(f"{name}: {quantity} arrived, but only {owed} are owed.")
        line["quantity_open"] = _text(owed - quantity)
        receipt = {
            "receipt_number": f"REC-SIM-{len(self.rows('receipts')) + 1}",
            "po_number": line["po_number"],
            "po_line_number": line["line_number"],
            "quantity_received": _text(quantity),
            "received_date": day.isoformat(),
            "verification": "pending",
        }
        self.rows("receipts").append(receipt)
        return receipt

    def verify(self, receipt):
        """Receiving checks a delivery, and its parts become stock."""
        receipt["verification"] = "verified"
        part = next(
            line["part"] for line in self.rows("po_lines")
            if line["po_number"] == receipt["po_number"]
            and line["line_number"] == receipt["po_line_number"]
        )
        if part not in self.stock:
            self.stock[part] = {"part": part, "quantity_on_hand": "0"}
            self.rows("stock").append(self.stock[part])
        total = self.on_hand(part) + Decimal(receipt["quantity_received"])
        self.stock[part]["quantity_on_hand"] = _text(total)

    def issue(self, job_number):
        """Hand a released job the parts it still needs, as far as they are on the shelf."""
        if self.status(job_number) != "released":
            raise Impossible(f"{job_number} is not released, so it is issued no parts.")
        for line in self._of_job("bom_lines", job_number):
            issued = Decimal(line["quantity_issued"] or 0)
            quantity = min(
                Decimal(line["quantity_required"]) - issued, self.on_hand(line["part"])
            )
            if quantity > 0:
                line["quantity_issued"] = _text(issued + quantity)
                self.stock[line["part"]]["quantity_on_hand"] = _text(
                    self.on_hand(line["part"]) - quantity
                )

    def release(self, job_number):
        """Someone marks the job released, and it is issued its parts."""
        status = self.status(job_number)
        if status != "open":
            raise Impossible(f"{job_number} is {status}, so it cannot be released.")
        self.jobs[job_number]["status"] = "released"
        self.issue(job_number)

    def work(self, job_number, sequence, hours, day):
        """Work on a step for up to this many hours, and finish it when it has had all the hours
        it takes. The job is complete when its last step is finished (D-219)."""
        step = next(s for s in self.steps(job_number) if int(s["sequence"]) == sequence)
        name = f"{job_number} step {sequence}"
        if self.status(job_number) != "released":
            raise Impossible(f"{name}: the job is {self.status(job_number)}.")
        before = [int(s["sequence"]) for s in self.steps(job_number)]
        before = before[:before.index(sequence)]
        if not all(self.finished(job_number, earlier) for earlier in before):
            raise Impossible(f"{name}: an earlier step is not finished.")
        done = self.hours_worked(job_number, sequence)
        if not done and self.still_to_issue(job_number):
            raise Impossible(f"{name}: the job does not have all of its parts.")
        takes = Decimal(step["hours"]) + Decimal(
            self.problems.extra_hours.get((job_number, sequence), 0)
        )
        # A step that had already run over when the simulation started needs one more day.
        hours = min(hours, takes - done) if takes > done else hours
        center = step["work_center"]
        self._worked_today[center] += hours
        if self._worked_today[center] > self.hours_available(center, day):
            raise Impossible(f"{name}: nobody at {center} has the hours on {day}.")
        finished = done + hours >= takes
        self.rows("hours_worked").append({
            "job": job_number, "revision": step["revision"], "sequence": step["sequence"],
            "work_date": day.isoformat(), "hours_worked": _text(hours),
            "step_finished": "yes" if finished else "no",
        })
        if finished and sequence == int(self.steps(job_number)[-1]["sequence"]):
            self.jobs[job_number]["status"] = "complete"
