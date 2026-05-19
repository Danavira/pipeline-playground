from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from typing import Optional
from uuid import UUID, uuid4


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


@dataclass
class BISSeries:
    series_key: str
    freq: str
    freq_label: str
    measure: str
    measure_label: str
    position: str
    position_label: str
    instrument: str
    instrument_label: str
    denomination: str
    denomination_label: str
    currency_type: str
    currency_type_label: str
    parent_country: str
    parent_country_label: str
    rep_bank_type: str
    rep_bank_type_label: str
    rep_country: str
    rep_country_label: str
    cp_sector: str
    cp_sector_label: str
    cp_country: str
    cp_country_label: str
    pos_type: str
    pos_type_label: str
    time_format: Optional[str] = None
    time_format_label: Optional[str] = None
    collection: Optional[str] = None
    collection_label: Optional[str] = None
    org_visibility: Optional[str] = None
    org_visibility_label: Optional[str] = None
    id: UUID = field(default_factory=uuid4)
    created_at: datetime = field(default_factory=_utcnow)
    updated_at: datetime = field(default_factory=_utcnow)


@dataclass
class BISObservation:
    series_id: UUID
    series_key: str
    period: str
    period_year: int
    period_quarter: int
    period_date: date
    value: Optional[float]
    id: UUID = field(default_factory=uuid4)
    created_at: datetime = field(default_factory=_utcnow)
    updated_at: datetime = field(default_factory=_utcnow)
