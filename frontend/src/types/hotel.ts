export type SupportedLanguage = 'fr' | 'en' | 'ar';

export type SuggestionIcon =
  | 'hotel'
  | 'clock'
  | 'waves'
  | 'map'
  | 'utensils'
  | 'car'
  | 'sparkles'
  | 'info';

export interface ThemeConfig {
  mode: 'dark' | 'light';
  primary: string;
  primary_light: string;
  primary_dark: string;
  background: string;
  surface: string;
  surface_elevated: string;
  text: string;
  muted: string;
  user_bubble_text: string;
  overlay_tint: string;
  font_heading: string;
  font_body: string;
}

export interface BrandingConfig {
  logo_url: string;
  background_url: string;
  theme: ThemeConfig;
}

export interface SuggestedQuestion {
  icon: SuggestionIcon;
  title: string;
  query: string;
}

export interface HotelSummary {
  id: string;
  slug: string;
  name: string;
  subtitle: string;
  is_demo: boolean;
  city: string;
  country: string;
  logo_url: string;
  supported_languages: SupportedLanguage[];
  default_language: SupportedLanguage;
  theme: ThemeConfig;
}

export interface HotelConfig {
  id: string;
  slug: string;
  name: string;
  subtitle: string;
  is_demo: boolean;
  description: Partial<Record<SupportedLanguage, string>>;
  location: {
    city: string;
    region?: string | null;
    country: string;
    address: string;
    landmarks: string[];
  };
  contact: {
    phone?: string | null;
    email?: string | null;
    website?: string | null;
    reception_hours?: string | null;
  };
  branding: BrandingConfig;
  supported_languages: SupportedLanguage[];
  default_language: SupportedLanguage;
  welcome_greeting: Partial<Record<SupportedLanguage, string>>;
  welcome_message: Partial<Record<SupportedLanguage, string>>;
  suggested_questions: Partial<Record<SupportedLanguage, SuggestedQuestion[]>>;
  check_in_out: {
    check_in: string;
    check_out: string;
    notes: Partial<Record<SupportedLanguage, string>>;
  };
  fallback_contact: {
    message: Partial<Record<SupportedLanguage, string>>;
    phone?: string | null;
    email?: string | null;
    website?: string | null;
  };
}

export interface SourceChunk {
  id: string;
  source: string;
  page?: number | null;
  score: number;
}

export interface ChatMessage {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  language?: SupportedLanguage;
  sources?: SourceChunk[];
  usedFallback?: boolean;
}

export interface ChatApiResponse {
  hotel_id: string;
  hotel_name: string;
  session_id: string;
  language: SupportedLanguage;
  response: string;
  sources: SourceChunk[];
  used_fallback: boolean;
  processing_time: number;
}

export interface SessionHistoryResponse {
  hotel_id: string;
  session_id: string;
  messages: Array<{
    role: 'user' | 'assistant';
    content: string;
    language?: SupportedLanguage | null;
    sources: SourceChunk[];
    created_at: string;
  }>;
}

export interface HealthResponse {
  status: 'ok' | 'degraded';
  hotels_loaded: number;
  embedding_model: string;
  llm_provider: string;
  ollama_reachable: boolean;
  ollama_model: string;
  ollama_model_available: boolean;
  vector_store_ready: boolean;
}
