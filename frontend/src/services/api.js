import axios from "axios";

const API_BASE_URL = (
  import.meta.env.VITE_API_BASE_URL ||
  "https://smart-algorithm-optimizer.onrender.com"
).replace(/\/$/, "");

const apiClient = axios.create({
  baseURL: API_BASE_URL,
  timeout: 25000,
});

function extractErrorMessage(error, fallback) {
  if (error.response?.data?.detail) {
    return error.response.data.detail;
  }
  if (error.code === "ECONNABORTED") {
    return "The request timed out. Please try again.";
  }
  if (!error.response) {
    return "Unable to reach the backend server. Please make sure the API is running.";
  }
  return fallback;
}

export async function searchLocations(name) {
  try {
    const response = await apiClient.get("/api/weather/search", {
      params: { name: name.trim() },
    });
    return response.data;
  } catch (error) {
    throw new Error(extractErrorMessage(error, "Unable to search locations."));
  }
}

export async function getWeatherByDate({ latitude, longitude, selectedDate }) {
  try {
    const response = await apiClient.get("/api/weather/by-date", {
      params: {
        latitude,
        longitude,
        selected_date: selectedDate,
      },
    });
    return response.data;
  } catch (error) {
    if (error.response?.status === 429) {
      throw new Error(
        "Weather service is temporarily busy. Please try again in a few minutes."
      );
    }
    throw new Error(extractErrorMessage(error, "Unable to fetch weather details."));
  }
}

export async function predictRain({ Humidity, Pressure, Temperature, WindSpeed }) {
  try {
    const response = await apiClient.post("/api/predict", {
      Humidity,
      Pressure,
      Temperature,
      WindSpeed,
    });
    return response.data;
  } catch (error) {
    if (error.response?.status === 503) {
      const err = new Error(
        "Prediction service is temporarily unavailable. Please try again later."
      );
      err.status = 503;
      throw err;
    }
    throw new Error(extractErrorMessage(error, "Unable to generate rain prediction."));
  }
}

export { API_BASE_URL };
