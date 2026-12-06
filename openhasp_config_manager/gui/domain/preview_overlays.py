"""What the floating panels of the preview say: the counts of the problems of the page, and the instances of a part."""

import re
from typing import Sequence, Tuple

from openhasp_config_manager.gui.domain.problems import Problem, Severity

# the folders of the paths in the description of an instance (see `PlateSession.describe_instance`)
_FOLDERS = re.compile(r"[^\s>(]*/")


def short_instance(description: str) -> str:
    """:return: the description of an instance without the folders of its files, e.g. "page.jsonl:4 (id=20)\""""
    return _FOLDERS.sub("", description)


def problems_summary(problems: Sequence[Problem]) -> Tuple[str, Severity]:
    """:return: e.g. "2 errors, 1 warning", and the worst severity among them (a warning if there are none)"""
    errors = sum(problem.severity == Severity.ERROR for problem in problems)
    warnings = len(problems) - errors
    parts = [
        f"{count} {name}{'' if count == 1 else 's'}" for count, name in ((errors, "error"), (warnings, "warning")) if count
    ]
    return ", ".join(parts), Severity.ERROR if errors else Severity.WARNING
