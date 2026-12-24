import type { SupportedLanguage } from '../types/hotel';

export interface TranslationStrings {
  skipToContent: string;
  conciergeHeaderLabel: string;
  openMenuAria: string;
  closeMenuAria: string;
  languageLabel: string;
  hotelsSectionTitle: string;
  demoBadge: string;
  recentHistoryTitle: string;
  noHistory: string;
  newConversation: string;
  checkInLabel: string;
  checkOutLabel: string;
  statusOnline: string;
  statusDegraded: string;
  statusOffline: string;
  thinkingText: string;
  inputLabel: string;
  inputPlaceholder: string;
  sendButtonAria: string;
  sourcesLabel: string;
  verifiedNotice: string;
  connectionError: string;
  hotelLoadError: string;
  retryLabel: string;
  loadingConcierge: string;
  selectAnotherHotel: string;
}

export const TRANSLATIONS: Record<SupportedLanguage, TranslationStrings> = {
  fr: {
    skipToContent: 'Aller au contenu principal',
    conciergeHeaderLabel: 'Concierge IA • Hotel Chatbot',
    openMenuAria: 'Ouvrir le menu de navigation',
    closeMenuAria: 'Fermer le menu de navigation',
    languageLabel: 'Langue',
    hotelsSectionTitle: 'Établissements',
    demoBadge: 'Démo',
    recentHistoryTitle: 'Historique récent',
    noHistory: 'Aucune conversation en cours.',
    newConversation: 'Nouvelle conversation',
    checkInLabel: 'Check-in',
    checkOutLabel: 'Check-out',
    statusOnline: 'Concierge En Ligne',
    statusDegraded: 'Mode Base Documentaire',
    statusOffline: 'Serveur Indisponible',
    thinkingText: 'Le concierge consulte les informations vérifiées...',
    inputLabel: 'Votre question au concierge',
    inputPlaceholder: 'Posez votre question (services, horaires, restaurant, accès)...',
    sendButtonAria: 'Envoyer le message',
    sourcesLabel: 'Sources vérifiées',
    verifiedNotice: 'Réponses basées uniquement sur la documentation vérifiée de cet hôtel.',
    connectionError:
      'Veuillez m’excuser, le serveur du concierge est momentanément inaccessible. Veuillez réessayer dans quelques instants.',
    hotelLoadError:
      'Impossible de charger cet établissement. Vérifiez le lien ou sélectionnez un hôtel disponible.',
    retryLabel: 'Réessayer',
    loadingConcierge: 'Chargement du concierge...',
    selectAnotherHotel: 'Choisir un établissement disponible',
  },
  en: {
    skipToContent: 'Skip to main content',
    conciergeHeaderLabel: 'AI Concierge • Hotel Chatbot',
    openMenuAria: 'Open navigation menu',
    closeMenuAria: 'Close navigation menu',
    languageLabel: 'Language',
    hotelsSectionTitle: 'Properties',
    demoBadge: 'Demo',
    recentHistoryTitle: 'Recent questions',
    noHistory: 'No conversation yet.',
    newConversation: 'New conversation',
    checkInLabel: 'Check-in',
    checkOutLabel: 'Check-out',
    statusOnline: 'Concierge Online',
    statusDegraded: 'Knowledge-Only Mode',
    statusOffline: 'Service Unavailable',
    thinkingText: 'Checking verified property information...',
    inputLabel: 'Your message to the concierge',
    inputPlaceholder: 'Ask about amenities, hours, dining, shuttle, or policies...',
    sendButtonAria: 'Send message',
    sourcesLabel: 'Verified sources',
    verifiedNotice: 'Answers strictly grounded in verified property documentation.',
    connectionError:
      'I apologize, the concierge service is temporarily unreachable. Please try again shortly.',
    hotelLoadError:
      'Unable to load this property configuration. Please check the link or choose an available hotel.',
    retryLabel: 'Retry',
    loadingConcierge: 'Loading concierge...',
    selectAnotherHotel: 'Choose an available property',
  },
  ar: {
    skipToContent: 'الانتقال إلى المحتوى الرئيسي',
    conciergeHeaderLabel: 'المساعد الذكي • Hotel Chatbot',
    openMenuAria: 'فتح قائمة التنقل',
    closeMenuAria: 'إغلاق قائمة التنقل',
    languageLabel: 'اللغة',
    hotelsSectionTitle: 'الفنادق المتاحة',
    demoBadge: 'تجريبي',
    recentHistoryTitle: 'الأسئلة الأخيرة',
    noHistory: 'لا توجد محادثة حالياً.',
    newConversation: 'محادثة جديدة',
    checkInLabel: 'تسجيل الوصول',
    checkOutLabel: 'المغادرة',
    statusOnline: 'المساعد متصل الآن',
    statusDegraded: 'وضع الوثائق الموثقة',
    statusOffline: 'الخدمة غير متاحة',
    thinkingText: 'جارٍ التحقق من المعلومات المعتمدة للفندق...',
    inputLabel: 'رسالتك إلى المساعد الفندقي',
    inputPlaceholder: 'اسأل عن الخدمات، أوقات العمل، المطاعم، النقل أو السياسات...',
    sendButtonAria: 'إرسال الرسالة',
    sourcesLabel: 'المصادر المعتمدة',
    verifiedNotice: 'تعتمد الإجابات حصرياً على الوثائق المعتمدة لهذا الفندق.',
    connectionError:
      'نعتذر، تعذر الاتصال بخدمة المساعد حالياً. يرجى المحاولة مرة أخرى بعد قليل.',
    hotelLoadError:
      'تعذر تحميل إعدادات هذا الفندق. يرجى التحقق من الرابط أو اختيار فندق متاح.',
    retryLabel: 'إعادة المحاولة',
    loadingConcierge: 'جارٍ تحميل المساعد...',
    selectAnotherHotel: 'اختر فندقاً متاحاً',
  },
};

export const LANGUAGE_DISPLAY_NAMES: Record<SupportedLanguage, string> = {
  fr: 'FR',
  en: 'EN',
  ar: 'AR',
};
