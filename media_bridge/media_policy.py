"""Which media this installation may process, shared by every route that converts media."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

REGION_ENV = "MEDIA_BRIDGE_V2_REGION"
GRADE_ENV = "MEDIA_BRIDGE_V2_SECURITY_GRADE"
REGION_HEADER = "X-Media-Bridge-Region"
GRADE_HEADER = "X-Media-Bridge-Security-Grade"
MEDIA_POLICY_DENIED_CODE = "media_policy_denied"
MEDIA_POLICY_DENIED_MESSAGE = (
    "The declared region or security grade does not allow media processing here."
)
SECURITY_GRADES = ("PUBLIC", "INTERNAL", "CONFIDENTIAL", "RESTRICTED")


@dataclass(frozen=True)
class V2Settings:
    """Where this installation processes media; unset values deny every conversion."""

    region: str | None
    security_grade: str | None

    def allows(self, region: str, security_grade: str) -> bool:
        return (
            self.region is not None
            and self.security_grade in SECURITY_GRADES
            and region == self.region
            and security_grade in SECURITY_GRADES
            and SECURITY_GRADES.index(security_grade) <= SECURITY_GRADES.index(self.security_grade)
        )

    def allows_declared(self, regions: Sequence[str], security_grades: Sequence[str]) -> bool:
        """Check request headers; a missing or repeated value is a denial, never a guess."""

        return (
            len(regions) == 1
            and len(security_grades) == 1
            and self.allows(regions[0], security_grades[0])
        )

    def headers(self) -> dict[str, str]:
        if self.region is None or self.security_grade is None:
            return {}
        return {REGION_HEADER: self.region, GRADE_HEADER: self.security_grade}


def v2_settings_from_environment(environment: Mapping[str, str]) -> V2Settings:
    region = environment.get(REGION_ENV, "").strip() or None
    grade = environment.get(GRADE_ENV, "").strip() or None
    if grade is not None and grade not in SECURITY_GRADES:
        raise ValueError(f"{GRADE_ENV} must be one of {', '.join(SECURITY_GRADES)}")
    return V2Settings(region, grade)
