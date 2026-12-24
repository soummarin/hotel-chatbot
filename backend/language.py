"""Multilingual detection and localized response helpers (FR / EN / AR)."""

from __future__ import annotations

import re

from backend.models import HotelConfig, LanguageInput, SupportedLanguage

_ARABIC_RE = re.compile(r"[\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF]")
_FRENCH_ACCENT_RE = re.compile(r"[àâäéèêëîïôöùûüçœæÀÂÄÉÈÊËÎÏÔÖÙÛÜÇŒÆ]")
_FRENCH_WORDS_RE = re.compile(
    r"\b(bonjour|bonsoir|merci|hôtel|hotel|quels?|quelles?|horaires?|heure|heures|"
    r"puis-je|est-ce|animaux|piscine|chambre|chambres|petit-déjeuner|petit|"
    r"déjeuner|dîner|navette|aéroport|où|comment|tarif|tarifs|prix|réserver|"
    r"sont-ils|proposez|avez-vous|disponible|ouvert|ouverte|bonjour)\b",
    re.IGNORECASE,
)
_ENGLISH_WORDS_RE = re.compile(
    r"\b(hello|hi|good\s+(?:morning|evening)|what|when|where|which|how|does|do\s+you|"
    r"is\s+there|are\s+there|are\s+pets|check-in|check-out|breakfast|pool|spa|"
    r"airport|shuttle|parking|rooms?|price|rates?|available|open|hours|please|thank)\b",
    re.IGNORECASE,
)

LANGUAGE_LABELS: dict[SupportedLanguage, str] = {
    "fr": "French (français)",
    "en": "English",
    "ar": "Arabic (العربية)",
}

_GENERIC_FALLBACK: dict[SupportedLanguage, str] = {
    "fr": (
        "Je ne dispose pas de cette information précise dans la documentation vérifiée de l'hôtel."
    ),
    "en": (
        "I do not have that specific information in the hotel's verified documentation."
    ),
    "ar": (
        "لا تتوفر لديّ هذه المعلومة المحددة في الوثائق المعتمدة للفندق."
    ),
}

_LLM_UNAVAILABLE_PREFIX: dict[SupportedLanguage, str] = {
    "fr": (
        "Le service de génération conversationnelle (Ollama) est temporairement indisponible. "
        "Voici néanmoins les éléments vérifiés concernant votre demande :"
    ),
    "en": (
        "The conversational generation service (Ollama) is temporarily unavailable. "
        "Here is the verified information related to your request:"
    ),
    "ar": (
        "خدمة المحادثة الذكية (Ollama) غير متاحة مؤقتاً. "
        "إليكم المعلومات الموثقة المتعلقة بطلبكم:"
    ),
}

_PROMPT_INJECTION_REFUSAL: dict[SupportedLanguage, str] = {
    "fr": (
        "Je suis le concierge virtuel dédié exclusivement à {hotel_name} et je ne peux répondre "
        "qu'aux questions concernant cet établissement."
    ),
    "en": (
        "I am the virtual concierge dedicated exclusively to {hotel_name} and can only assist "
        "with questions about this property."
    ),
    "ar": (
        "أنا المساعد الافتراضي المخصص حصرياً لفندق {hotel_name} ولا يمكنني الإجابة إلا عن "
        "الأسئلة المتعلقة بهذا الفندق."
    ),
}

_BOOKING_UNAVAILABLE_PREFIX: dict[SupportedLanguage, str] = {
    "fr": (
        "Je ne peux pas vérifier la disponibilité des chambres en temps réel, effectuer une "
        "réservation ni confirmer un séjour."
    ),
    "en": (
        "I cannot check real-time room availability, process bookings, or issue reservation "
        "confirmations."
    ),
    "ar": (
        "لا يمكنني التحقق من توفر الغرف في الوقت الفعلي أو إتمام الحجوزات أو تأكيدها."
    ),
}


def detect_message_language(
    text: str, default: SupportedLanguage = "fr"
) -> SupportedLanguage:
    """Heuristically detect FR, EN, or AR from a guest message."""
    if _ARABIC_RE.search(text):
        return "ar"

    fr_score = len(_FRENCH_ACCENT_RE.findall(text)) * 2 + len(
        _FRENCH_WORDS_RE.findall(text)
    ) * 3
    en_score = len(_ENGLISH_WORDS_RE.findall(text)) * 3

    if fr_score > en_score and fr_score > 0:
        return "fr"
    if en_score > fr_score and en_score > 0:
        return "en"
    if _FRENCH_ACCENT_RE.search(text):
        return "fr"
    return default


def resolve_response_language(
    requested: LanguageInput | None,
    message: str,
    hotel: HotelConfig,
) -> SupportedLanguage:
    """Resolve the target response language respecting explicit choice and hotel support."""
    if requested and requested != "auto" and requested in hotel.supported_languages:
        return requested

    detected = detect_message_language(message, default=hotel.default_language)
    if detected in hotel.supported_languages:
        return detected
    return hotel.default_language


def build_fallback_message(hotel: HotelConfig, language: SupportedLanguage) -> str:
    """Build a safe localized fallback message with verified hotel contact info."""
    contact_msg = hotel.fallback_contact.message.get(language) or hotel.fallback_contact.message.get(
        hotel.default_language, ""
    )
    prefix = _GENERIC_FALLBACK[language]

    details: list[str] = []
    if hotel.fallback_contact.phone:
        details.append(f"Tel: {hotel.fallback_contact.phone}")
    if hotel.fallback_contact.email:
        details.append(f"Email: {hotel.fallback_contact.email}")
    if hotel.fallback_contact.website:
        details.append(hotel.fallback_contact.website)

    parts = [prefix]
    if contact_msg:
        parts.append(contact_msg)
    if details:
        parts.append(" | ".join(details))
    return "\n\n".join(parts)


def build_degraded_rag_response(
    hotel: HotelConfig,
    language: SupportedLanguage,
    snippets: list[str],
) -> str:
    """Return verified retrieved snippets safely when Ollama is unreachable."""
    if not snippets:
        return build_fallback_message(hotel, language)
    header = _LLM_UNAVAILABLE_PREFIX[language]
    bullet_lines = "\n".join(f"- {s.strip()}" for s in snippets[:3] if s.strip())
    return f"{header}\n\n{bullet_lines}"


def build_injection_refusal(hotel: HotelConfig, language: SupportedLanguage) -> str:
    """Return a polite refusal when prompt-injection or cross-tenant probing is detected."""
    template = _PROMPT_INJECTION_REFUSAL[language]
    return template.format(hotel_name=hotel.name)


def build_booking_unavailable_message(
    hotel: HotelConfig, language: SupportedLanguage
) -> str:
    """Safely refuse live reservation/availability fabrication and share fallback contact."""
    contact_msg = hotel.fallback_contact.message.get(language) or hotel.fallback_contact.message.get(
        hotel.default_language, ""
    )
    details: list[str] = []
    if hotel.fallback_contact.phone:
        details.append(f"Tel: {hotel.fallback_contact.phone}")
    if hotel.fallback_contact.email:
        details.append(f"Email: {hotel.fallback_contact.email}")
    if hotel.fallback_contact.website:
        details.append(hotel.fallback_contact.website)

    parts = [_BOOKING_UNAVAILABLE_PREFIX[language]]
    if contact_msg:
        parts.append(contact_msg)
    if details:
        parts.append(" | ".join(details))
    return "\n\n".join(parts)
