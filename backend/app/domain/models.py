"""
Central import of all domain entities.

This file ensures all SQLAlchemy models are loaded and their relationships
can be resolved. Import this file before using any model in queries.
"""
from app.domain.shared.entity import Base

from app.domain.organization.entity import Organization, OrganizationMembership
from app.domain.user.entity import User
from app.domain.user.totp_backup_code import UserTotpBackupCode
from app.domain.game.entity import GameCategory, Game
from app.domain.media.entity import Media, AuditLog, EmailLog
from app.domain.messaging.entity import (
    OrgChannelIntegration,
    OrgMessageRun,
    OrgMessageSchedule,
    WhatsappAuthKey,
)
from app.domain.gm_credit.entity import (
    GmCreditLedgerEntry,
    GmCreditRedemption,
    GmCreditStore,
)
from app.domain.night.entity import (
    GameSystem,
    GameSystemAlias,
    NightBooking,
    NightOccurrence,
    NightSeries,
    NightSeriesRoomTable,
    NightTable,
    Room,
    RoomTable,
    Venue,
)

__all__ = [
    "Base",
    "Organization",
    "OrganizationMembership",
    "User",
    "UserTotpBackupCode",
    "GameCategory",
    "Game",
    "Media",
    "AuditLog",
    "EmailLog",
    "Venue",
    "Room",
    "RoomTable",
    "GameSystem",
    "GameSystemAlias",
    "NightSeries",
    "NightSeriesRoomTable",
    "NightOccurrence",
    "NightTable",
    "NightBooking",
    "OrgMessageSchedule",
    "OrgMessageRun",
    "OrgChannelIntegration",
    "WhatsappAuthKey",
    "GmCreditStore",
    "GmCreditLedgerEntry",
    "GmCreditRedemption",
]