# Hotel Chatbot — Frontend

React + TypeScript + Vite single-page application for the **Hotel Chatbot** multi-hotel AI concierge.

## Features

- **Dynamic Hotel Configuration**: Loads hotel metadata, welcome copy, suggested prompts, and color theme from `/api/hotels` and `/api/hotels/{slug}` (`?hotel=<slug>` URL query routing supported).
- **Runtime Theme Injection**: Converts per-hotel hex palettes into CSS custom properties (`src/utils/theme.ts`) without duplicating components.
- **Multilingual & RTL**: Supports French (`fr`), English (`en`), and Arabic (`ar`) with centralized translations (`src/i18n/`) and automatic `dir="rtl"` / `lang` updates.
- **Pure-React Markdown Rendering**: Safely formats headings, bold/italic text, inline code, lists, and `https`/`mailto`/`tel` links without `dangerouslySetInnerHTML` (`src/components/MarkdownMessage.tsx`).
- **Accessible Responsive Drawer**: Mobile overlay drawer with backdrop click, `Escape` dismissal, focus restoration, and per-hotel `localStorage` session persistence.

## Environment Variables

- `VITE_API_BASE_URL`: Backend API origin (defaults to `http://localhost:8000`).

## Scripts

```bash
npm install        # Install dependencies
npm run dev        # Start Vite dev server (http://localhost:5173)
npm run build      # TypeScript check (tsc -b) + production bundle
npm run lint       # Run ESLint
npm test           # Run Vitest + React Testing Library tests
```
