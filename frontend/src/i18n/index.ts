import { TRANSLATIONS, LANGUAGE_DISPLAY_NAMES, type TranslationStrings } from './translations';
import type { SupportedLanguage } from '../types/hotel';

export function getTranslations(language: SupportedLanguage): TranslationStrings {
  return TRANSLATIONS[language] ?? TRANSLATIONS.fr;
}

export function isRtlLanguage(language: SupportedLanguage): boolean {
  return language === 'ar';
}

export { LANGUAGE_DISPLAY_NAMES };
export type { TranslationStrings };
