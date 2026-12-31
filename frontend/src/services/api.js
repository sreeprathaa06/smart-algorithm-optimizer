
import axios from "axios";

// Local development uses localhost.
// Deployment uses the Render environment variable.
const API_BASE_URL = (
  import.meta.env.VITE_API_BASE_URL ||
  (import.meta.env.DEV
    ? "http://127.0.0.1:8000"
    : "https://smart-algorithm-optimizer.onrender.com")
).replace(/\/+$/, "");

const apiClient = axios.create({
  baseURL: API_BASE_URL,
  timeout: 60000,
  headers: {
    "Content-Type": "application/json",
  },
});

// Common error handling
function extractErrorMessage(error, fallback) {
  const status = error.response?.status;
  const detail = error.response?.data?.detail;

  if (status === 429) {
    return "Weather service is temporarily busy. Please try again shortly.";
  }

  if (status === 503) {
    return detail || "Service temporarily unavailable. Please try again.";
  }

  if (status === 502) {
    return detail || "Weather provider returned an error. Please try again.";
  }

  if (status === 400) {
    return detail || "Invalid request. Please check your selected date and location.";
  }

  if (status === 404) {
    return detail || "No weather data found for the selected date.";
  }

  if (status >= 500) {
    return detail || "Backend server error. Please try again later.";
  }

  if (error.code === "ECONNABORTED") {
    return "The request timed out. Please try again.";
  }

  if (!error.response) {
    return "Unable to reach the backend. Check whether the server is running.";
  }

  return detail || fallback;
}

// Search locations
export async function searchLocations(name) {
  try {
    const response = await apiClient.get("/api/weather/search", {
      params: {
        name: name.trim(),
      },
    });

    return response.data;
  } catch (error) {
    throw new Error(
      extractErrorMessage(error, "Unable to search locations.")
    );
  }
}

// Fetch weather for a selected date
export async function getWeatherByDate({
  latitude,
  longitude,
  selectedDate,
}) {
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
    throw new Error(
      extractErrorMessage(
        error,
        "Unable to fetch weather details."
      )
    );
  }
}

// Predict rain using the trained ML model
export async function predictRain({
  Humidity,
  Pressure,
  Temperature,
  WindSpeed,
}) {
  try {
    const response = await apiClient.post("/api/predict", {
      Humidity,
      Pressure,
      Temperature,
      WindSpeed,
    });

    return response.data;
  } catch (error) {
    throw new Error(
      extractErrorMessage(
        error,
        "Unable to generate rain prediction."
      )
    );
  }
}

// Export API URL for debugging
export { API_BASE_URL };
