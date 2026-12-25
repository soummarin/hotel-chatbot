"""Legacy utility that generated the initial `Brochure_Renaissance_Tlemcen.pdf` asset.

Retained for reference only; the multi-hotel application loads verified documents from
`hotels/<slug>/docs/`. Requires `fpdf2` (declared in `requirements.txt`).
"""

from fpdf import FPDF

class PDF(FPDF):
    def header(self):
        self.set_font('helvetica', 'B', 15)
        self.cell(0, 10, 'RENAISSANCE TLEMCEN HOTEL', 0, 1, 'C')
        self.ln(10)

    def footer(self):
        self.set_y(-15)
        self.set_font('helvetica', 'I', 8)
        self.cell(0, 10, f'Page {self.page_no()}', 0, 0, 'C')

def generate_brochure():
    pdf = PDF()
    pdf.add_page()
    
    content = [
        ("Bienvenue au Renaissance Tlemcen", 
         "Découvrez l'élégance et le raffinement de notre établissement 5 étoiles, niché sur le plateau de Lalla Setti, offrant une vue panoramique sur la ville historique de Tlemcen."),
        
        ("Nos Chambres et Suites",
         "Toutes nos chambres offrent une literie premium, une connexion Wi-Fi haut débit gratuite, une machine à café Nespresso et un service d'étage 24h/24. L'heure d'arrivée (check-in) est fixée à 15h00 et l'heure de départ (check-out) à 12h00."),
        
        ("Restaurants et Bars",
         "- Arabesque : Restaurant principal proposant une cuisine internationale et locale. Ouvert pour le petit-déjeuner (6h30-10h30), le déjeuner (12h30-15h00) et le dîner (19h00-23h00).\n"
         "- Alcazar : Restaurant signature méditerranéen.\n"
         "- Mirage : Lounge bar élégant ouvert de 16h00 à 1h00 du matin."),
        
        ("Spa et Bien-être",
         "Le Spa Renaissance est ouvert tous les jours de 9h00 à 21h00. Il propose une piscine intérieure chauffée, un hammam traditionnel, un sauna, et une salle de sport ouverte 24h/24 pour les résidents. Les réservations pour les massages sont obligatoires."),
        
        ("Services de l'Hôtel",
         "- Navette Aéroport : Service gratuit disponible sur réservation.\n"
         "- Parking : Parking souterrain gratuit et sécurisé pour nos clients.\n"
         "- Animaux : Pour garantir la tranquillité de nos clients, les animaux de compagnie ne sont pas autorisés dans l'établissement.\n"
         "- Événements : Nos salles de conférence peuvent accueillir jusqu'à 500 personnes."),
         
        ("Attractions Locales",
         "L'hôtel est à 15 minutes du Palais El Mechouar, et à 20 minutes des Cascades d'El Ourit. Notre concierge se fera un plaisir d'organiser vos excursions.")
    ]
    
    for title, text in content:
        pdf.set_font('helvetica', 'B', 14)
        pdf.set_text_color(212, 175, 55) # Gold color
        pdf.cell(0, 10, title, 0, 1, 'L')
        
        pdf.set_font('helvetica', '', 12)
        pdf.set_text_color(50, 50, 50)
        pdf.multi_cell(0, 8, text)
        pdf.ln(5)
        
    pdf.output('Brochure_Renaissance_Tlemcen.pdf')

if __name__ == "__main__":
    generate_brochure()
