# Phase Zero Audit: Renaissance Tlemcen Data Comparison & Embedding Evaluation

## 1. Brochure vs Legacy `FAQ_Renaissance_Tlemcen.pdf` Comparison

The legacy file `data/FAQ_Renaissance_Tlemcen.pdf` was recovered in read-only inspection from the original repository's Git HEAD (`Hotel-Rennaisance-ChatBot`, commit `218e95d`) and consolidated without overwriting `data_docs/Brochure_Renaissance_Tlemcen.pdf`.

### Facts Confirmed by Both Documents
- **Check-in / Check-out**: 15:00 check-in, 12:00 check-out.
- **Pets**: Not permitted on the property.
- **Parking**: Free on-site parking (brochure specifies free secure underground parking; legacy FAQ adds free valet service).
- **Spa & Fitness**: Renaissance Health Club & Spa (09:00–21:00 per brochure) and 24/7 fitness center for residents.
- **Airport Shuttle**: Free airport shuttle available on reservation.
- **Wi-Fi**: High-speed Wi-Fi available (brochure states complimentary high-speed Wi-Fi; legacy FAQ specifies complimentary in-room Wi-Fi for Marriott Bonvoy members booking directly).
- **Swimming Pool**: Brochure describes a heated indoor spa pool; legacy FAQ describes an outdoor swimming pool (both preserved accurately).

### Facts Recovered Exclusively from Legacy `FAQ_Renaissance_Tlemcen.pdf`
- **Nearest Airport**: Zenata – Messali El Hadj (TLM), ~29.2 km; shuttle also available for Es Senia (Oran).
- **Additional Amenities & Services**: Free valet service, tennis court, complimentary buffet breakfast, laundry service, 24-hour front desk, wake-up call service, mobile key service, gift shop, M Club lounge for eligible guests.
- **EV Charging**: **No** electric vehicle charging stations available on-site.
- **Additional Nearby Attractions**: Observatoire Mirador, Grande Mosquée de Tlemcen, Mausolée de Sidi Boumediene, Musée de Tlemcen, Château de la Mansourah, Parc National de Tlemcen (in addition to Palais El Mechouar at 15 min and Cascades d'El Ourit at 20 min from the brochure).

### Missing / Unpublished Information (Explicitly Not Invented)
- Direct telephone number, email address, and official booking URL.
- Street number / postal code beyond "Plateau de Lalla Setti, Tlemcen, Algérie".
- Room categories, room counts, nightly pricing, and real-time room availability.
- Booking, deposit, cancellation, early check-in, and late check-out fee policies.
- Opening hours for **Alcazar** restaurant, outdoor pool, tennis court, M Club lounge, and gift shop.
- Massage pricing, laundry tariff, conference rental pricing, and Oran shuttle pricing/schedule.
- Accessibility / PRM room specifications.

---

## 2. Multilingual Embedding Model Comparison (Apple M2, 8 GB RAM)

| Model | Dimensions | Approx. Size | FR / EN / AR Empirical Separation | Local Cache Status | Decision |
|---|---|---|---|---|---|
| `all-mpnet-base-v2` (previous) | 768 | ~420 MB | FR `0.47` vs `0.32`, EN `0.37` vs `-0.06`, AR `0.16` vs `0.11` | Cached | Replaced (poor Arabic & weak discrimination) |
| `paraphrase-multilingual-MiniLM-L12-v2` | 384 | ~470 MB | FR `0.40` vs `-0.12`, EN `0.45` vs `-0.10`, AR `0.56` vs `-0.07` | **Already cached** | **Selected default** (fast, strong FR/EN/AR, fits 8 GB RAM with Ollama) |
| `paraphrase-multilingual-mpnet-base-v2` | 768 | ~1.1 GB | High multilingual accuracy | Not cached (download needed) | Supported via `EMBEDDING_MODEL` env var |
| `BAAI/bge-m3` | 1024 | ~2.27 GB | SOTA multilingual dense/sparse | Not cached (heavy on 8 GB RAM) | Supported via `EMBEDDING_MODEL` env var |
