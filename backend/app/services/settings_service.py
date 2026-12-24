"""Application settings service with encrypted server-side Gemini API key handling."""

from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.security import SecretVault, mask_api_key
from app.models import AppSettings, ConsentAuditLog
from app.schemas import AppSettingsOut, AppSettingsUpdate


class SettingsService:
    """Loads, updates, and safely serializes persisted settings."""

    def __init__(self, settings: Settings, vault: SecretVault) -> None:
        self.env = settings
        self.vault = vault

    async def get_or_create(self, db: AsyncSession) -> AppSettings:
        row = await db.get(AppSettings, 1)
        if row is None:
            row = AppSettings(
                id=1,
                live_model=self.env.gemini_live_model,
                text_model=self.env.gemini_text_model,
                outgoing_voice=self.env.gemini_default_voice,
                incoming_voice="Zephyr",
                noise_suppression_enabled=self.env.audio_enable_noise_suppression,
                agc_enabled=self.env.audio_enable_agc,
                echo_guard_enabled=self.env.audio_enable_echo_guard,
                store_transcripts_by_default=self.env.privacy_store_transcripts_default,
                record_audio_by_default=self.env.privacy_record_audio_default,
            )
            db.add(row)
            await db.commit()
            await db.refresh(row)
        return row

    def resolve_gemini_api_key(self, row: AppSettings) -> tuple[str, str]:
        """Return (api_key, source) preferring env var over encrypted DB entry."""
        if self.env.gemini_api_key.strip():
            return self.env.gemini_api_key.strip(), "env"
        if row.encrypted_gemini_api_key:
            decrypted = self.vault.decrypt(row.encrypted_gemini_api_key)
            if decrypted:
                return decrypted, "stored"
        return "", "none"

    def to_schema(self, row: AppSettings) -> AppSettingsOut:
        key, source = self.resolve_gemini_api_key(row)
        return AppSettingsOut(
            gemini_key_configured=bool(key),
            gemini_key_hint=mask_api_key(key),
            gemini_key_source=source,
            live_model=row.live_model,
            text_model=row.text_model,
            outgoing_voice=row.outgoing_voice,
            incoming_voice=row.incoming_voice,
            speech_speed=row.speech_speed,
            voice_cloning_enabled=row.voice_cloning_enabled,
            default_mode=row.default_mode,
            communication_style=row.communication_style,
            auto_delivery_enabled=row.auto_delivery_enabled,
            preview_sensitive_info=row.preview_sensitive_info,
            warn_uncertain_numbers=row.warn_uncertain_numbers,
            improve_grammar=row.improve_grammar,
            mix_language_support=row.mix_language_support,
            physical_mic_id=row.physical_mic_id,
            virtual_mic_output_id=row.virtual_mic_output_id,
            headphones_output_id=row.headphones_output_id,
            loopback_input_id=row.loopback_input_id,
            input_gain=row.input_gain,
            outgoing_gain=row.outgoing_gain,
            incoming_gain=row.incoming_gain,
            noise_suppression_enabled=row.noise_suppression_enabled,
            noise_suppression_strength=row.noise_suppression_strength,
            agc_enabled=row.agc_enabled,
            echo_guard_enabled=row.echo_guard_enabled,
            auto_reconnect_devices=row.auto_reconnect_devices,
            vad_mode=row.vad_mode,
            push_to_talk_key=row.push_to_talk_key,
            store_transcripts_by_default=row.store_transcripts_by_default,
            record_audio_by_default=row.record_audio_by_default,
            require_client_consent_reminder=row.require_client_consent_reminder,
            retention_days=row.retention_days,
            ui_language=row.ui_language,
            theme=row.theme,
            onboarding_completed=row.onboarding_completed,
            updated_at=row.updated_at,
        )

    async def update(self, db: AsyncSession, payload: AppSettingsUpdate) -> AppSettingsOut:
        row = await self.get_or_create(db)
        data = payload.model_dump(exclude_unset=True)
        for field, value in data.items():
            setattr(row, field, value)
        row.updated_at = datetime.now(UTC)
        await db.commit()
        await db.refresh(row)
        return self.to_schema(row)

    async def set_gemini_api_key(self, db: AsyncSession, api_key: str) -> AppSettingsOut:
        row = await self.get_or_create(db)
        row.encrypted_gemini_api_key = self.vault.encrypt(api_key.strip())
        row.updated_at = datetime.now(UTC)
        await db.commit()
        await db.refresh(row)
        return self.to_schema(row)

    async def clear_gemini_api_key(self, db: AsyncSession) -> AppSettingsOut:
        row = await self.get_or_create(db)
        row.encrypted_gemini_api_key = ""
        row.updated_at = datetime.now(UTC)
        await db.commit()
        await db.refresh(row)
        return self.to_schema(row)

    async def log_consent(
        self,
        db: AsyncSession,
        *,
        event_type: str,
        scope: str,
        granted: bool,
        details: str = "",
    ) -> ConsentAuditLog:
        entry = ConsentAuditLog(
            event_type=event_type,
            scope=scope,
            granted="granted" if granted else "revoked",
            details=details,
        )
        db.add(entry)
        await db.commit()
        await db.refresh(entry)
        return entry

    async def list_consent_logs(self, db: AsyncSession, limit: int = 50) -> list[ConsentAuditLog]:
        stmt = select(ConsentAuditLog).order_by(ConsentAuditLog.created_at.desc()).limit(limit)
        res = await db.execute(stmt)
        return list(res.scalars().all())
