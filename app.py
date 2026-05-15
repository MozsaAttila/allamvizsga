from flask import Flask, redirect, render_template, request, url_for, jsonify
from state import SELECTED_POINTS, ROUTE_POINTS
from osm_logic import (
    build_route_segments,
    get_cities_by_county,
    generate_city_map,
    get_amenity_types,
    get_city_graph
)

ROMANIAN_COUNTIES = [
    "Alba", "Arad", "Argeș", "Bacău", "Bihor", "Bistrița-Năsăud",
    "Botoșani", "Brăila", "Brașov", "București", "Buzău",
    "Caraș-Severin", "Călărași", "Cluj", "Constanța", "Covasna",
    "Dâmbovița", "Dolj", "Galați", "Giurgiu", "Gorj", "Harghita",
    "Hunedoara", "Ialomița", "Iași", "Ilfov", "Maramureș",
    "Mehedinți", "Mureș", "Neamț", "Olt", "Prahova",
    "Satu Mare", "Sălaj", "Sibiu", "Suceava", "Teleorman",
    "Timiș", "Tulcea", "Vâlcea", "Vaslui", "Vrancea"
]

app = Flask(__name__)


@app.route("/", methods=["GET", "POST"])
def index():
    # 🔑 EGYSÉGES: GET-ből vagy POST-ból
    data = request.form if request.method == "POST" else request.args

    selected_county = data.get("county")
    selected_city = data.get("city")
    selected_amenity = data.get("amenity")

    cities = []
    amenities = []

    if selected_county:
        cities = get_cities_by_county(selected_county)

    map_html = None

    if selected_city:
      amenities = get_amenity_types(selected_city)
      fig = generate_city_map(
          selected_city,
          selected_amenity,
          selected_county
      )
      map_html = fig.render()

    total_length = 0
    if ROUTE_POINTS:
        G = get_city_graph(selected_city)
        segments = build_route_segments(G, ROUTE_POINTS)
        total_length = round(sum(seg["length"] for seg in segments), 1)

    return render_template(
        "index.html",
        counties=ROMANIAN_COUNTIES,
        cities=cities,
        amenities=amenities,
        selected_county=selected_county,
        selected_city=selected_city,
        selected_amenity=selected_amenity,
        selected_points=SELECTED_POINTS,
        total_length=total_length,
        map_html=map_html
    )

@app.route("/keep_point")
def keep_point():
    lat = float(request.args["lat"])
    lon = float(request.args["lon"])
    name = request.args.get("name", "Ismeretlen hely")
    city = request.args["city"]
    amenity = request.args.get("amenity")
    county = request.args.get("county")

    SELECTED_POINTS.append({
        "lat": lat,
        "lon": lon,
        "name": name,
        "amenity": amenity
    })

    return redirect(url_for(
        "index",
        county=county,
        city=city,
        amenity=amenity
    ))


@app.route("/route", methods=["POST"])
def build_route():
    global ROUTE_POINTS
    ROUTE_POINTS.clear()
    ROUTE_POINTS.extend(request.json)
    return jsonify({"status": "ok"})


if __name__ == "__main__":
    app.run(debug=True)
