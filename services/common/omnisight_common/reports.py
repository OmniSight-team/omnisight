"""Incident reports (slice 13, D-74): the values `query` and `reporter` share."""

from enum import StrEnum


class ReportStatus(StrEnum):
    """A report's generation, in order; `done` and `failed` are final (OMNI-1302)."""

    QUEUED = "queued"  # asked for; waiting for the reporter
    GATHERING_EVIDENCE = "gathering_evidence"  # Algorithm 6 lines 1-10 (OMNI-1303)
    WRITING = "writing"  # line 11, the vision-language model (OMNI-1304)
    DONE = "done"
    FAILED = "failed"  # the reason is in `reports.error`


RUNNING = (ReportStatus.QUEUED, ReportStatus.GATHERING_EVIDENCE, ReportStatus.WRITING)
