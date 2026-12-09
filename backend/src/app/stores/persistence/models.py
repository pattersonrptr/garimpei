from datetime import UTC, datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import relationship

from src.app.infrastructure.database_config import Base


class Store(Base):
    """Store SQLAlchemy model (table source_websites)."""

    __tablename__ = "source_websites"

    id = Column(Integer, primary_key=True)
    name = Column(String(255), unique=True, nullable=False)
    base_url = Column(String(255), nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime, default=lambda: datetime.now(UTC), nullable=False)
    updated_at = Column(
        DateTime,
        default=lambda: datetime.now(UTC),
        onupdate=lambda: datetime.now(UTC),
        nullable=False,
    )

    # Relationships
    # passive_deletes="all": deleting a store never touches its offers, so the
    # foreign key refuses to delete a store that still has offers.
    products = relationship(
        "Product", back_populates="source_website", passive_deletes="all"
    )
    search_configs = relationship(
        "SavedSearch",
        secondary="search_config_source_website",
        back_populates="source_websites",
    )
    price_alerts = relationship(
        "PriceAlert",
        secondary="price_alert_source_website",
        back_populates="source_websites",
    )


class StoreRunState(Base):
    """What the daily collection remembers about a store between runs (Phase 6,
    slice 6f-2a, decision 16). One row per store, deleted with the store."""

    __tablename__ = "store_run_states"
    __table_args__ = (
        CheckConstraint("failed_attempts >= 0", name="ck_store_run_states_attempts"),
        CheckConstraint(
            "last_offer_count IS NULL OR last_offer_count >= 0",
            name="ck_store_run_states_offer_count",
        ),
    )

    store_id = Column(
        Integer,
        ForeignKey("source_websites.id", ondelete="CASCADE"),
        primary_key=True,
    )
    last_run = Column(Date, nullable=True)
    last_blocked = Column(Date, nullable=True)
    paused_until = Column(Date, nullable=True)
    failed_on = Column(Date, nullable=True)
    failed_attempts = Column(Integer, nullable=False, default=0)
    last_offer_count = Column(Integer, nullable=True)
    last_error = Column(Text, nullable=True)
