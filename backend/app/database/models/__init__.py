"""The tables of MediGuard. database/schema.sql is the same schema as plain SQL."""

from app.database.models.accounts import (
    ApprovalStatus,
    AuditEvent,
    Notification,
    Role,
    User,
)
from app.database.models.base import (
    Base,
)
from app.database.models.catalogue import (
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
from app.database.models.checks import (
    FindingKind,
    FlaggedReport,
    ReviewStatus,
    Verification,
    VerificationDetail,
    VerificationFinding,
    VerificationStatus,
)
from app.database.models.codes import (
    MedicineQrCode,
    QrScan,
    ScanReview,
    ScanStatus,
)
from app.database.models.prices import (
    PriceComparison,
    PriceRecord,
    PriceType,
)
from app.database.models.rare import (
    ApprovalInCountry,
    AvailabilityRecord,
    CountryStatus,
    MarketingStatus,
    OrphanStatus,
    RareMedicine,
    SupplyStatus,
)
from app.database.models.reviews import (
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
    "User",
    "Verification",
    "VerificationDetail",
    "VerificationFinding",
    "VerificationStatus",
]
