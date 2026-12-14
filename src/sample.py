"""Fictional records for the local review workspace."""

import csv

SAMPLE = """Northstar Logistics|North Star Logistics Pvt Ltd|42 Residency Road, Bengaluru|42 Residency Rd, Bangalore
Bloom & Co|Bloom and Company|18 Park Street, Kolkata|18 Park St, Central Kolkata
Atlas Technologies|Atlas Technology Solutions|101 Market Street, San Francisco|101 Market St, San Francisco
Olive Kitchen|Olive Kitchen & Bar|23 Hill Road, Mumbai|72 Hill Road, Mumbai
Vertex Systems|Vertex Systems Inc|80 Congress Street, Boston|80 Congress St, Boston
Cedar Finance|Cedar Financial|12 Ashok Nagar, Chennai|12 Ashok Nagar, Chennai
Horizon Health|Horizon Healthcare|8 Sunset Blvd, Los Angeles|8 Sunset Boulevard, Los Angeles
Bluebird Studio|Blue Bird Studios|21 Indiranagar, Bengaluru|21 Indiranagar, Bangalore
Maison Lumière|Maison Lumiere|15 Rue de Rivoli, Paris|15 Rue de Rivoli, Paris
Pioneer Labs|Pioneer Labs|77 Lake Road, Pune|4 Delhi Road, Jaipur
Ember Coffee|Ember Coffee Roasters|5 Chapel Street, Austin|5 Chapel St, Austin
Fern Interiors|Fern Interior Design|17 Oak Avenue, Portland|17 Oak Ave, Portland
Saffron Foods|Saffron Foods Pvt Ltd|51 Church Street, Bengaluru|51 Church St, Bangalore
Orbit Retail|Orbit Retail|16 Main Street, Dallas|45 Bay Road, Miami
Riverstone Dental|River Stone Dentistry|29 Bridge Road, Seattle|29 Bridge Rd, Seattle
Echo Media|Echo Media LLC|7 Hudson Street, New York|7 Hudson St, New York
Lumen Design|Lumen Design Atelier|3 Rue Nationale, Lyon|3 Rue Nationale, Lyon
Stonegate Capital|Stonegate Capital Inc|88 Wall Street, New York|88 Wall St, New York
Maple Bookstore|Maple Books|12 College Road, Pune|12 College Rd, Pune
Juniper Café|Juniper Cafe|79 Madison Avenue, New York|79 Madison Ave, New York
Terra Works|Terra Works|32 Forest Avenue, Denver|85 Lake Street, Boston
Summit Insurance|Summit Insurance Group|17 Water Street, Chicago|17 Water St, Chicago
Copper Leaf|Copperleaf|14 MG Road, Hyderabad|14 MG Rd, Hyderabad
Pacific Trading|Pacific Trading LLC|39 Harbor Drive, Seattle|39 Harbor Dr, Seattle
Willow Textiles|Willow Fabrics|32 Anna Road, Chennai|32 Anna Road, Chennai
Coral Travel|Coral Travel Services|6 Canal Road, Kochi|6 Canal Rd, Kochi
Slate Architects|Slate Architects LLC|68 Franklin Street, Chicago|68 Franklin St, Chicago
Violet Bakery|Violet Bakery|18 Rue Victor Hugo, Nice|23 Rue Pasteur, Lyon
Arcadia Motors|Arcadia Motor Works|40 Airport Road, Delhi|40 Airport Rd, Delhi
Jade Consulting|Jade Consulting Pvt Ltd|6 Outer Ring Road, Bengaluru|6 Outer Ring Rd, Bangalore
Field Supply|Field Supply|76 Jackson Drive, Austin|8 Birch Street, Houston
Pearl Optics|Pearl Optical|55 Nehru Road, Mumbai|55 Nehru Rd, Mumbai"""


def generate():
    files = [open(f"examples/source{i}.csv", "w") for i in (1, 2, 3)]
    writers = [csv.writer(f) for f in files]
    for w in writers:
        w.writerow(["entity_id", "business_name", "business_address", "country"])
    for i, line in enumerate(SAMPLE.splitlines(), 1):
        a, b, x, y = line.split("|")
        c = (
            "France"
            if "Rue" in x
            else "India"
            if x.split(", ")[1]
            in "Bengaluru Kolkata Mumbai Chennai Pune Hyderabad Kochi Delhi".split()
            else "US"
        )
        w = 1 + i % 2
        writers[0].writerow([f"S1-{100 + i}", a, x, c])
        writers[w].writerow([f"S{w + 1}-{300 + i}", b, y, c])
    for f in files:
        f.close()


if __name__ == "__main__":
    generate()
