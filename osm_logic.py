import osmnx as ox
import folium
from urllib.parse import quote
import networkx as nx

from state import SELECTED_POINTS, ROUTE_POINTS

ox.settings.log_console = False
ox.settings.use_cache = True

GRAPH_CACHE = {}
AMENITY_CACHE = {}



def get_cities_by_county(county_name):
    tags = {
        "boundary": "administrative",
        "admin_level": ["8"],
        "place": ["city", "town"]
    }

    gdf = ox.features_from_place(
        f"{county_name}, Romania",
        tags=tags
    )

    cities = (
        gdf["name"]
        .dropna()
        .unique()
        .tolist()
    )

    cities.sort()
    return cities

# ---------------- GRAPH ----------------
GRAPH_READY = set()

def get_city_graph(city_name):
    if city_name not in GRAPH_CACHE:
        G = ox.graph_from_place(
            f"{city_name}, Romania",
            network_type="walk",
            simplify=True,
            retain_all=False
        )
        GRAPH_CACHE[city_name] = G
        GRAPH_READY.add(city_name)
    return GRAPH_CACHE[city_name]



# ---------------- AMENITIES ----------------

def load_city_amenities(city_name):
    if city_name in AMENITY_CACHE:
        return AMENITY_CACHE[city_name]

    # város határának lekérése
    city_gdf = ox.geocode_to_gdf(f"{city_name}, Romania")
    polygon = city_gdf.geometry.iloc[0]

    # ÖSSZES amenity lekérése
    gdf = ox.features_from_polygon(
        polygon,
        tags={"amenity": True}
    )

    # csak ahol van amenity érték
    gdf = gdf[gdf["amenity"].notna()]

    AMENITY_CACHE[city_name] = gdf
    return gdf

def get_amenity_types(city_name):
    gdf = load_city_amenities(city_name)
    return sorted(gdf["amenity"].astype(str).unique().tolist())



def get_amenities_by_type(city_name, amenity):
    gdf = load_city_amenities(city_name)
    return gdf[gdf["amenity"] == amenity]


# ---------------- MAP ----------------

def generate_city_map(city_name, amenity=None, county=None):
    G = get_city_graph(city_name)

    nodes = ox.graph_to_gdfs(G, edges=False)
    center = nodes.geometry.union_all().centroid

    fig = folium.Figure(width="100%", height="600px")
    m = folium.Map(
        location=[center.y, center.x],
        zoom_start=13,
        tiles="cartodbpositron"
    )
    fig.add_child(m)

    for p in SELECTED_POINTS:
        lat = p["lat"]
        lon = p["lon"]

        folium.CircleMarker(
          location=[lat, lon],
          radius=7,
          color="green",
          fill=True,
          fill_color="green",
          fill_opacity=0.9,
          tooltip="Kiválasztott pont"
      ).add_to(m)
    
    #utvonal
    print("!!!!")
    print(ROUTE_POINTS)
    if ROUTE_POINTS:
        route_geoms = build_route_geometry(city_name, ROUTE_POINTS)
        if route_geoms:
            for geom in route_geoms:
                folium.GeoJson(
                    geom,
                    style_function=lambda _: {
                        "color": "blue",
                        "weight": 4,
                        "opacity": 0.8
                    }
                ).add_to(m)

    if amenity:
        gdf = get_amenities_by_type(city_name, amenity)
        for _, row in gdf.iterrows():
            if row.geometry.geom_type != "Point":
                continue

            lat, lon = row.geometry.y, row.geometry.x

            if any(p["lat"] == lat and p["lon"] == lon for p in SELECTED_POINTS):
              continue

            color = "red"

            name = row.get("name")
            street = row.get("addr:street")
            housenumber = row.get("addr:housenumber")

            name = str(name) if name == name else "Ismeretlen hely"
            street = str(street) if street == street else ""
            housenumber = str(housenumber) if housenumber == housenumber else ""

            address = " ".join(p for p in [street, housenumber] if p)
            safe_name = quote(name)

            keep_url = (
                f"/keep_point?"
                f"lat={lat}&lon={lon}"
                f"&name={safe_name}"
                f"&county={county}"
                f"&city={city_name}"
                f"&amenity={amenity}"
            )

            popup_text = f"""
            <b>{name}</b><br>
            {address if address else "Cím nem elérhető"}<br><br>
            <a href="{keep_url}">
                <button>MegtarT</button>
            </a>
            """

            popup = folium.Popup(popup_text, max_width=300)
            tooltip = folium.Tooltip(name)

            folium.CircleMarker(
                location=[lat, lon],
                radius=6,
                color=color,
                fill=True,
                fill_color=color,
                fill_opacity=0.9,
                tooltip=tooltip,
                popup=popup
            ).add_to(m)

    return fig

def build_route_geometry(city_name, route_points):
    if len(route_points) < 2:
        return None

    G = get_city_graph(city_name)
    route_coords = []

    for i in range(len(route_points) - 1):
        p1 = route_points[i]
        p2 = route_points[i + 1]

        n1 = ox.distance.nearest_nodes(G, p1["lon"], p1["lat"])
        n2 = ox.distance.nearest_nodes(G, p2["lon"], p2["lat"])

        path = nx.shortest_path(G, n1, n2, weight="length")

        edges = ox.utils_graph.route_to_gdf(G, path)
        route_coords.extend(edges.geometry.tolist())

    return route_coords
