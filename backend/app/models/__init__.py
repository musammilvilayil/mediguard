"""The tables of MediGuard. database/schema.sql is the same schema as plain SQL."""

from app.models.accounts import (
    ApprovalStatus,
    AuditEvent,
    Notification,
    Role,
    User,
)
from app.models.base import (
    Base,
)
from app.models.catalogue import (
    ActiveIngredient,
    DataSource,
    DataSyncLog,
    InformationBasis,
    Manufacturer,
    Medicine,
    MedicineBatch,
    MedicineInformation,
    MedicineIngredient,
    MedicineInteraction,
    SyncStatus,
)
from app.models.checks import (
    FindingKind,
    FlaggedReport,
    ReviewStatus,
    Verification,
    VerificationDetail,
    VerificationFinding,
    VerificationStatus,
)
from app.models.codes import (
    MedicineQrCode,
    QrScan,
    ScanReview,
    ScanStatus,
)
from app.models.prices import (
    PriceComparison,
    PriceRecord,
    PriceType,
)
from app.models.rare import (
    ApprovalInCountry,
    AvailabilityRecord,
    ClinicalTrial,
    CountryStatus,
    MarketingStatus,
    OrphanStatus,
    RareMedicine,
    SupplyStatus,
    TrialStatus,
)
from app.models.reviews import (
    ExpertReviewActivity,
    ExpertReviewRequest,
    ExpertReviewResponse,
    ExpertReviewStatus,
)

__all__ = [
    "ActiveIngredient",
    "ApprovalInCountry",
    "ApprovalStatus",
    "AuditEvent",
    "AvailabilityRecord",
    "Base",
    "ClinicalTrial",
    "CountryStatus",
    "DataSource",
    "DataSyncLog",
    "ExpertReviewActivity",
    "ExpertReviewRequest",
    "ExpertReviewResponse",
    "ExpertReviewStatus",
    "FindingKind",
    "FlaggedReport",
    "InformationBasis",
    "Manufacturer",
    "MarketingStatus",
    "Medicine",
    "MedicineBatch",
    "MedicineInformation",
    "MedicineIngredient",
    "MedicineInteraction",
    "MedicineQrCode",
    "Notification",
    "OrphanStatus",
    "PriceComparison",
    "PriceRecord",
    "PriceType",
    "QrScan",
    "RareMedicine",
    "ReviewStatus",
    "Role",
    "ScanReview",
    "ScanStatus",
    "SupplyStatus",
    "SyncStatus",
    "TrialStatus",
    "User",
    "Verification",
    "VerificationDetail",
    "VerificationFinding",
    "VerificationStatus",
]
