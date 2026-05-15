import osmnx as ox
import folium
from urllib.parse import quote
import networkx as nx
from shapely import LineString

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
    if ROUTE_POINTS:
        G = get_city_graph(city_name)
        segments = build_route_segments(G, ROUTE_POINTS)

        for idx, seg in enumerate(segments, start=1):
            streets_html = "<br>".join(seg["streets"])

            popup_html = f"""
            <b>{idx}. szakasz</b><br>
            Hossz: {seg["length"]} m<br><br>
            <b>Utcák sorrendben:</b><br>
            {streets_html}
            """

            folium.GeoJson(
                seg["geometry"],
                style_function=lambda _: {
                    "color": "blue",
                    "weight": 4,
                    "opacity": 0.8
                },
                tooltip=f"{idx}. szakasz – {seg['length']} m",
                popup=folium.Popup(popup_html, max_width=300)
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
                <button>Megtart</button>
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
    route_lines = []

    for i in range(len(route_points) - 1):
        p1 = route_points[i]
        p2 = route_points[i + 1]

        n1 = ox.distance.nearest_nodes(G, float(p1["lon"]), float(p1["lat"]))
        n2 = ox.distance.nearest_nodes(G, float(p2["lon"]), float(p2["lat"]))

        path = nx.shortest_path(G, n1, n2, weight="length")

        coords = [(G.nodes[n]["x"], G.nodes[n]["y"]) for n in path]
        route_lines.append(LineString(coords))

    return route_lines

def build_route_segments(G, route_points):
    """
    Visszaad egy listát szakaszokról:
    [
      {
        "geometry": LineString(geometriai alakzat),
        "length": méter,
        "streets": [utcanév1, utcanév2, ...]
      },
      ...
    ]
    """
    segments = []

    for i in range(len(route_points) - 1):
        p1 = route_points[i]
        p2 = route_points[i + 1]

        lat1, lon1 = float(p1["lat"]), float(p1["lon"])
        lat2, lon2 = float(p2["lat"]), float(p2["lon"])

        n1 = ox.distance.nearest_nodes(G, lon1, lat1)
        n2 = ox.distance.nearest_nodes(G, lon2, lat2)

        path = nx.shortest_path(G, n1, n2, weight="length")

        coords = []
        streets = []
        total_length = 0.0

        for u, v in zip(path[:-1], path[1:]):
            edge_data = G.get_edge_data(u, v)
            edge = list(edge_data.values())[0]

            coords.append((G.nodes[u]["x"], G.nodes[u]["y"]))
            total_length += edge.get("length", 0)

            name = edge.get("name")
            if isinstance(name, list):
                current_names = name
            elif isinstance(name, str):
                current_names = [name]
            else:
                current_names = ["Ismeretlen utca (legrövidebb út)"]
            
            for street in current_names:
                if not streets or streets[-1] != street:
                    streets.append(street)

        coords.append((G.nodes[path[-1]]["x"], G.nodes[path[-1]]["y"]))

        segments.append({
            "geometry": LineString(coords),
            "length": round(total_length, 1),
            "streets": streets
        })

    return segments
