"""Weather for Scottish islands, one at a time, with a small picture. Data: Open-Meteo."""
import time

import requests

from src.plugins.base import PluginBase, PluginResult

URL = "https://api.open-meteo.com/v1/forecast"
PLACES = [("TIREE", 56.50, -6.87), ("NESS", 58.49, -6.23), ("KIRKWALL", 58.98, -2.96)]

# Each {nn} is one coloured tile: 64 orange, 65 yellow, 67 blue, 68 violet, 69 white, 70 black.
R, O, Y, B, V, W, K = ("{%d}" % n for n in (63, 64, 65, 67, 68, 69, 70))
ART = {
    "sun": [B + Y + B, Y + O + Y, B + Y + B],
    "night": [V + V + V, V + W + V, V + V + V],
    "cloud": [B + W + B, W + W + W, B + B + B],
    "fog": [W + W + W, B + B + B, W + W + W],
    "rain": [W + W + W, B + K + B, K + B + K],
    "snow": [W + W + W, W + K + W, K + W + K],
    "storm": [V + V + V, K + Y + K, Y + K + K],
}


def describe(code, is_day):
    """Turn a WMO weather code into (word, picture)."""
    if code <= 1:
        return ("SUNNY", "sun") if is_day else ("CLEAR", "night")
    if code <= 3:
        return "CLOUDY", "cloud"
    if code <= 48:
        return "FOG", "fog"
    if code <= 57:
        return "DRIZZLE", "rain"
    if code <= 67:
        return "RAIN", "rain"
    if code <= 77 or code in (85, 86):
        return "SNOW", "snow"
    if code <= 82:
        return "SHOWERS", "rain"
    return "STORM", "storm"


class IslandWeatherPlugin(PluginBase):
    _cache = {"at": 0, "readings": None}

    @property
    def plugin_id(self):
        return "island_weather"

    def _readings(self):
        c = self._cache
        if time.time() - c["at"] >= 900:  # fetch all three every 15 minutes
            c["at"] = time.time()
            try:
                r = requests.get(URL, timeout=10, params={
                    "latitude": ",".join(str(p[1]) for p in PLACES),
                    "longitude": ",".join(str(p[2]) for p in PLACES),
                    "current": "temperature_2m,weather_code,wind_speed_10m,is_day",
                    "wind_speed_unit": "mph"})
                r.raise_for_status()
                c["readings"] = [x["current"] for x in r.json()]
            except (requests.RequestException, ValueError, KeyError, TypeError):
                c["readings"] = None  # never show old weather as current
        return c["readings"]

    def fetch_data(self) -> PluginResult:
        readings = self._readings()
        if not readings:
            return PluginResult(available=False, error="Cannot read the island weather")
        seconds = max(int(self.config.get("seconds_per_island") or 60), 30)
        turn = int(time.time() // seconds) % len(PLACES)
        now = readings[turn]
        word, picture = describe(now["weather_code"], now["is_day"])
        temp, wind = round(now["temperature_2m"]), round(now["wind_speed_10m"])
        texts = [PLACES[turn][0], f"{word} {temp}C"[:11], f"WIND {wind}MPH"[:11]]
        lines = [f"{art} {text}" for art, text in zip(ART[picture], texts)]
        data = {f"line_{i}": line for i, line in enumerate(lines, 1)}
        data.update(island=texts[0], condition=word, temp=str(temp), wind=str(wind))
        return PluginResult(available=True, data=data, formatted_lines=lines)


Plugin = IslandWeatherPlugin
