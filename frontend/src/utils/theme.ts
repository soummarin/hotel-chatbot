import type { SupportedLanguage, ThemeConfig } from '../types/hotel';
import { isRtlLanguage } from '../i18n';

function hexToRgbChannels(hex: string): string {
  const cleaned = hex.replace('#', '').trim();
  if (cleaned.length !== 6) return '212 175 55';
  const r = Number.parseInt(cleaned.slice(0, 2), 16);
  const g = Number.parseInt(cleaned.slice(2, 4), 16);
  const b = Number.parseInt(cleaned.slice(4, 6), 16);
  if ([r, g, b].some(Number.isNaN)) return '212 175 55';
  return `${r} ${g} ${b}`;
}

export function applyHotelTheme(theme: ThemeConfig): void {
  const root = document.documentElement;
  root.style.setProperty('--theme-primary-rgb', hexToRgbChannels(theme.primary));
  root.style.setProperty('--theme-primary-light-rgb', hexToRgbChannels(theme.primary_light));
  root.style.setProperty('--theme-primary-dark-rgb', hexToRgbChannels(theme.primary_dark));
  root.style.setProperty('--theme-bg-rgb', hexToRgbChannels(theme.background));
  root.style.setProperty('--theme-surface-rgb', hexToRgbChannels(theme.surface));
  root.style.setProperty('--theme-surface-elevated-rgb', hexToRgbChannels(theme.surface_elevated));
  root.style.setProperty('--theme-text-rgb', hexToRgbChannels(theme.text));
  root.style.setProperty('--theme-muted-rgb', hexToRgbChannels(theme.muted));
  root.style.setProperty('--theme-user-bubble-text-rgb', hexToRgbChannels(theme.user_bubble_text));
  root.style.setProperty('--theme-overlay-rgb', hexToRgbChannels(theme.overlay_tint));
  root.style.setProperty('--font-heading', `'${theme.font_heading}'`);
  root.style.setProperty('--font-body', `'${theme.font_body}'`);
  root.style.colorScheme = theme.mode;
}

export function applyDocumentLocale(language: SupportedLanguage, hotelName?: string): void {
  const root = document.documentElement;
  root.lang = language;
  root.dir = isRtlLanguage(language) ? 'rtl' : 'ltr';
  if (hotelName) {
    document.title = `${hotelName} — Hotel Chatbot`;
  }
}
