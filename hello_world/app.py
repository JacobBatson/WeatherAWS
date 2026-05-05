import json
import os
import urllib.request
import time
from urllib.parse import quote

WEATHER_API_KEY = os.environ['WEATHER_API_KEY']
OPENWEATHER_API_KEY = os.environ['OPENWEATHER_API_KEY']

cache = {}
CACHE_TTL = 300

def get_coordinates(location):
    url = f"http://api.openweathermap.org/geo/1.0/direct?q={quote(location)}&limit=1&appid={OPENWEATHER_API_KEY}"
    with urllib.request.urlopen(url) as response:
        data = json.loads(response.read())
    if not data:
        raise ValueError(f"Location not found: {location}")
    return data[0]["lat"], data[0]["lon"]


def get_open_meteo(lat, lon):
    url = f"https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}&current_weather=true"
    with urllib.request.urlopen(url) as response:
        data = json.loads(response.read())
    return {
        "temperature_c": data["current_weather"]["temperature"],
        "wind_kph": data["current_weather"]["windspeed"],
    }

def get_weather_api(location):
    url = f"http://api.weatherapi.com/v1/current.json?key={WEATHER_API_KEY}&q={quote(location)}"
    with urllib.request.urlopen(url) as response:
        data = json.loads(response.read())
    return {
        "temperature_c": data["current"]["temp_c"],
        "condition": data["current"]["condition"]["text"],
        "humidity_pct": data["current"]["humidity"],
        "wind_kph": data["current"]["wind_kph"],
    }

def get_openweathermap(location):
    url = f"http://api.openweathermap.org/data/2.5/weather?q={quote(location)}&appid={OPENWEATHER_API_KEY}&units=metric"
    with urllib.request.urlopen(url) as response:
        data = json.loads(response.read())
    return {
        "temperature_c": data["main"]["temp"],
        "condition": data["weather"][0]["description"],
        "humidity_pct": data["main"]["humidity"],
        "wind_kph": data["wind"]["speed"],
    }

VALID_PROVIDERS = {"all", "weatherapi", "openmeteo", "openweathermap"}

def lambda_handler(event, context):
    params = event.get('queryStringParameters') or {}
    location = params.get('location', 'London')
    provider = params.get('provider', 'all')

    CORS_HEADERS = {
        "Access-Control-Allow-Origin": "*",
        "Access-Control-Allow-Headers": "Content-Type,x-api-key",
    }

    if provider not in VALID_PROVIDERS:
        return {
            "statusCode": 400,
            "headers": CORS_HEADERS,
            "body": json.dumps({"message": f"Invalid provider. Must be one of: {', '.join(VALID_PROVIDERS)}"})
        }

    cache_key = f"{location}:{provider}"

    if cache_key in cache:
        entry = cache[cache_key]
        if time.time() - entry["timestamp"] < CACHE_TTL:
            entry["data"]["cached"] = True
            return {
                "statusCode": 200,
                "headers": CORS_HEADERS,
                "body": json.dumps(entry["data"])
            }

    if provider == "weatherapi":
        d = get_weather_api(location)
        result = {
            "location": location,
            "temperature_c": round(d["temperature_c"], 1),
            "condition": d["condition"],
            "humidity_pct": d["humidity_pct"],
            "wind_kph": round(d["wind_kph"], 1),
            "sources": ["WeatherAPI"],
            "cached": False,
        }

    elif provider == "openmeteo":
        lat, lon = get_coordinates(location)
        d = get_open_meteo(lat, lon)
        result = {
            "location": location,
            "temperature_c": round(d["temperature_c"], 1),
            "condition": None,
            "humidity_pct": None,
            "wind_kph": round(d["wind_kph"], 1),
            "sources": ["Open-Meteo"],
            "cached": False,
        }

    elif provider == "openweathermap":
        d = get_openweathermap(location)
        result = {
            "location": location,
            "temperature_c": round(d["temperature_c"], 1),
            "condition": d["condition"],
            "humidity_pct": d["humidity_pct"],
            "wind_kph": round(d["wind_kph"], 1),
            "sources": ["OpenWeatherMap"],
            "cached": False,
        }

    else:  # all
        lat, lon = get_coordinates(location)
        weather_api_data = get_weather_api(location)
        open_meteo_data = get_open_meteo(lat, lon)
        openweather_data = get_openweathermap(location)
        result = {
            "location": location,
            "temperature_c": round((weather_api_data["temperature_c"] + open_meteo_data["temperature_c"] + openweather_data["temperature_c"]) / 3, 1),
            "condition": weather_api_data["condition"],
            "humidity_pct": round((weather_api_data["humidity_pct"] + openweather_data["humidity_pct"]) / 2),
            "wind_kph": round((weather_api_data["wind_kph"] + open_meteo_data["wind_kph"] + openweather_data["wind_kph"]) / 3, 1),
            "sources": ["WeatherAPI", "Open-Meteo", "OpenWeatherMap"],
            "cached": False,
        }

    cache[cache_key] = {
        "timestamp": time.time(),
        "data": result
    }

    return {
        "statusCode": 200,
        "headers": CORS_HEADERS,
        "body": json.dumps(result)
    }
