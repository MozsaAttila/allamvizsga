from flask import Flask, redirect, render_template, request, url_for
from osm_logic import (
    ROMANIAN_COUNTIES,
    SELECTED_POINTS,
    get_cities_by_county,
    generate_city_map,
    get_amenity_types
)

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

    return render_template(
        "index.html",
        counties=ROMANIAN_COUNTIES,
        cities=cities,
        amenities=amenities,
        selected_county=selected_county,
        selected_city=selected_city,
        selected_amenity=selected_amenity,
        map_html=map_html
    )

@app.route("/keep_point")
def keep_point():
    lat = float(request.args["lat"])
    lon = float(request.args["lon"])
    city = request.args["city"]
    amenity = request.args.get("amenity")
    county = request.args.get("county")

    SELECTED_POINTS.add((lat, lon))

    return redirect(url_for(
        "index",
        county=county,
        city=city,
        amenity=amenity
    ))



if __name__ == "__main__":
    app.run(debug=True)
