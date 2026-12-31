"""ParkSense web app. Run: python app.py   Then open http://127.0.0.1:5000"""
from datetime import date

from flask import Flask, jsonify, render_template, request, send_from_directory

import predict as ps
from live import live

app = Flask(__name__)
app.register_blueprint(live)


@app.get("/")
def home():
    return render_template("index.html", first=ps.FIRST_DAY, last=ps.LAST_DAY,
                           times=[(h / 2, ps.label(h / 2)) for h in range(ps.OPEN * 2, ps.CLOSE * 2 + 1)])


@app.get("/api/predict")
def api_predict():
    try:
        day = date.fromisoformat(request.args.get("date", ""))
        hour = float(request.args.get("hour", ""))
    except ValueError:
        return jsonify(error="Choose a valid date and time."), 400
    try:
        return jsonify(ps.predict(day, hour))
    except ValueError as error:
        return jsonify(error=str(error)), 400


@app.get("/sw.js")  # served from the root so it covers the whole app
def service_worker():
    return send_from_directory("static", "sw.js", mimetype="application/javascript")


if __name__ == "__main__":
    app.config["LOCAL_CONTROLS"] = True  # car buttons on the live map, on this computer only
    app.run()
