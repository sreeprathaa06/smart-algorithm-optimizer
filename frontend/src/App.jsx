import { useMemo, useState } from "react";
import {
  Calendar,
  Droplets,
  Gauge,
  Loader2,
  MapPin,
  Search,
  Thermometer,
  Wind,
} from "lucide-react";
import AboutSection from "./components/AboutSection.jsx";
import Footer from "./components/Footer.jsx";
import Header from "./components/Header.jsx";
import Hero from "./components/Hero.jsx";
import PredictionCard from "./components/PredictionCard.jsx";
import {
  API_BASE_URL,
  getWeatherByDate,
  predictRain,
  searchLocations,
} from "./services/api.js";

const STORAGE_KEY = "smart_irrigation_selected_location";

function getTodayString() {
  const now = new Date();
  const y = now.getFullYear();
  const m = String(now.getMonth() + 1).padStart(2, "0");
  const d = String(now.getDate()).padStart(2, "0");
  return `${y}-${m}-${d}`;
}

function loadSavedLocation() {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw);
    if (
      typeof parsed?.latitude === "number" &&
      typeof parsed?.longitude === "number" &&
      typeof parsed?.name === "string"
    ) {
      return parsed;
    }
    return null;
  } catch {
    return null;
  }
}

function formatMetric(value, unit = "") {
  if (value === null || value === undefined) return "N/A";
  return `${value}${unit ? ` ${unit}` : ""}`;
}

export default function App() {
  const today = useMemo(() => getTodayString(), []);

  const [query, setQuery] = useState("");
  const [searching, setSearching] = useState(false);
  const [searchError, setSearchError] = useState("");
  const [locations, setLocations] = useState([]);
  const [hasSearched, setHasSearched] = useState(false);

  const [selectedLocation, setSelectedLocation] = useState(loadSavedLocation);
  const [selectedDate, setSelectedDate] = useState(today);

  const [loadingWeather, setLoadingWeather] = useState(false);
  const [weatherError, setWeatherError] = useState("");
  const [weatherData, setWeatherData] = useState(null);

  const [predicting, setPredicting] = useState(false);
  const [predictionResult, setPredictionResult] = useState(null);
  const [predictionError, setPredictionError] = useState("");

  async function handleSearch(event) {
    event.preventDefault();
    const trimmed = query.trim();

    if (trimmed.length < 2) {
      setSearchError("Please enter at least 2 characters to search.");
      return;
    }

    setSearching(true);
    setSearchError("");
    setHasSearched(false);

    try {
      const data = await searchLocations(trimmed);
      setLocations(data.locations || []);
      setHasSearched(true);
    } catch (err) {
      setLocations([]);
      setSearchError(err.message);
    } finally {
      setSearching(false);
    }
  }

  function handleSelectLocation(place) {
    const saved = {
      name: place.name,
      district: place.district || "",
      state: place.state || "",
      country: place.country || "",
      latitude: Number(place.latitude),
      longitude: Number(place.longitude),
    };
    setSelectedLocation(saved);
    setLocations([]);
    setHasSearched(false);
    setWeatherData(null);
    setWeatherError("");
    setPredictionResult(null);
    setPredictionError("");
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(saved));
    } catch {
      // Ignore storage quota errors
    }
  }

  async function handleGetWeather() {
    if (!selectedLocation) {
      setWeatherError("Please search and select a location first.");
      return;
    }
    if (!selectedDate || selectedDate > today) {
      setWeatherError("Please select today or an earlier date.");
      return;
    }

    setLoadingWeather(true);
    setWeatherError("");
    setWeatherData(null);
    setPredictionResult(null);
    setPredictionError("");

    try {
      const data = await getWeatherByDate({
        latitude: selectedLocation.latitude,
        longitude: selectedLocation.longitude,
        selectedDate,
      });
      setWeatherData(data);
    } catch (err) {
      setWeatherError(err.message);
    } finally {
      setLoadingWeather(false);
    }
  }

  const dailyRecords = weatherData?.daily_data || [];
  const selectedDayRecord = useMemo(() => {
    if (dailyRecords.length === 0) return null;
    return dailyRecords.find((record) => record.date === selectedDate) || null;
  }, [dailyRecords, selectedDate]);

  const canPredict = Boolean(
    selectedDayRecord &&
      typeof selectedDayRecord.humidity_avg === "number" &&
      typeof selectedDayRecord.pressure_avg === "number" &&
      typeof selectedDayRecord.temperature_avg === "number" &&
      typeof selectedDayRecord.wind_speed_avg === "number"
  );

  async function handlePredict() {
    if (!canPredict || !selectedDayRecord) return;

    setPredicting(true);
    setPredictionResult(null);
    setPredictionError("");

    try {
      const result = await predictRain({
        Humidity: selectedDayRecord.humidity_avg,
        Pressure: selectedDayRecord.pressure_avg,
        Temperature: selectedDayRecord.temperature_avg,
        WindSpeed: selectedDayRecord.wind_speed_avg,
      });
      setPredictionResult(result);
    } catch (err) {
      setPredictionError(err.message);
    } finally {
      setPredicting(false);
    }
  }

  const units = weatherData?.units || {
    temperature: "°C",
    humidity: "%",
    pressure: "hPa",
    wind_speed: "km/h",
  };

  return (
    <div className="page-wrapper">
      <Header />
      <Hero />

      <main className="container main-content">
        <div id="weather" className="dashboard-grid">
          <section className="card">
            <div className="card-header">
              <h2>Select Location &amp; Date</h2>
              <span className="badge" title={API_BASE_URL}>
                Auto Fetch
              </span>
            </div>

            <form className="search-bar" onSubmit={handleSearch}>
              <div className="input-with-icon">
                <Search size={18} />
                <input
                  type="text"
                  placeholder="Search village, town, or district (e.g. Salem)"
                  value={query}
                  onChange={(e) => setQuery(e.target.value)}
                  aria-label="Search village, town, or district"
                />
              </div>
              <button type="submit" className="btn btn-primary" disabled={searching}>
                {searching ? "Searching..." : "Search"}
              </button>
            </form>

            {searchError && <p className="error-text">{searchError}</p>}

            {hasSearched && locations.length === 0 && !searchError && (
              <p className="muted-text">No matching locations found. Try another name.</p>
            )}

            {locations.length > 0 && (
              <ul className="location-results" aria-label="Location suggestions">
                {locations.map((place, idx) => (
                  <li key={`${place.latitude}-${place.longitude}-${idx}`}>
                    <button
                      type="button"
                      className="location-item"
                      onClick={() => handleSelectLocation(place)}
                    >
                      <MapPin size={16} className="icon-primary" />
                      <div>
                        <strong>{place.name}</strong>
                        <span>
                          {[place.district, place.state, place.country]
                            .filter(Boolean)
                            .join(", ")}
                        </span>
                      </div>
                      <small>
                        {Number(place.latitude).toFixed(4)},{" "}
                        {Number(place.longitude).toFixed(4)}
                      </small>
                    </button>
                  </li>
                ))}
              </ul>
            )}

            {selectedLocation && (
              <div className="selected-location">
                <MapPin size={18} className="icon-primary" />
                <div className="selected-location-text">
                  <strong>{selectedLocation.name}</strong>
                  <span>
                    {[selectedLocation.district, selectedLocation.state]
                      .filter(Boolean)
                      .join(", ")}
                  </span>
                </div>
                <small>
                  {selectedLocation.latitude.toFixed(4)},{" "}
                  {selectedLocation.longitude.toFixed(4)}
                </small>
              </div>
            )}

            <div className="date-field">
              <label htmlFor="selected-date">
                <Calendar size={16} />
                Select Date
              </label>
              <input
                id="selected-date"
                type="date"
                value={selectedDate}
                max={today}
                onChange={(e) => {
                  setSelectedDate(e.target.value);
                  setPredictionResult(null);
                  setPredictionError("");
                }}
              />
            </div>

            <button
              type="button"
              className="btn btn-primary full-width"
              disabled={!selectedLocation || loadingWeather}
              onClick={handleGetWeather}
            >
              {loadingWeather ? (
                <>
                  <Loader2 size={18} className="spin" /> Fetching Weather...
                </>
              ) : (
                "Get Weather Details"
              )}
            </button>

            {weatherError && <p className="error-text">{weatherError}</p>}
          </section>

          <PredictionCard
            canPredict={canPredict}
            predicting={predicting}
            predictionResult={predictionResult}
            predictionError={predictionError}
            onPredict={handlePredict}
          />
        </div>

        <section className="card weather-details-card">
          <div className="card-header">
            <h2>Weather Details</h2>
            {selectedLocation && weatherData && (
              <span className="muted-text">
                {selectedLocation.name} &middot; {weatherData.selected_date}
              </span>
            )}
          </div>

          {!weatherData && !loadingWeather && (
            <p className="muted-text">
              Select a location and date, then click{" "}
              <strong>Get Weather Details</strong> to load real weather data.
            </p>
          )}

          {loadingWeather && (
            <div className="loading-row">
              <Loader2 size={20} className="spin icon-primary" />
              <span>Loading weather details from backend...</span>
            </div>
          )}

          {weatherData && !selectedDayRecord && !loadingWeather && (
            <p className="error-text">
              Weather data was returned, but no record was found for{" "}
              {selectedDate}.
            </p>
          )}

          {selectedDayRecord && !loadingWeather && (
            <>
              <p className="selected-day-note">
                Showing daily averages for{" "}
                <strong>{selectedDayRecord.date}</strong> (source:{" "}
                {weatherData.data_source})
              </p>

              <div className="metrics-grid">
                <div className="metric-card">
                  <Droplets size={22} className="icon-primary" />
                  <span>Humidity</span>
                  <strong>
                    {formatMetric(selectedDayRecord.humidity_avg, units.humidity)}
                  </strong>
                </div>
                <div className="metric-card">
                  <Gauge size={22} className="icon-primary" />
                  <span>Pressure</span>
                  <strong>
                    {formatMetric(selectedDayRecord.pressure_avg, units.pressure)}
                  </strong>
                </div>
                <div className="metric-card">
                  <Thermometer size={22} className="icon-primary" />
                  <span>Temperature</span>
                  <strong>
                    {formatMetric(
                      selectedDayRecord.temperature_avg,
                      units.temperature
                    )}
                  </strong>
                </div>
                <div className="metric-card">
                  <Wind size={22} className="icon-primary" />
                  <span>Wind Speed</span>
                  <strong>
                    {formatMetric(
                      selectedDayRecord.wind_speed_avg,
                      units.wind_speed
                    )}
                  </strong>
                </div>
              </div>

              {dailyRecords.length > 1 && (
                <>
                  <h3 className="table-heading">7-Day Weather Window</h3>
                  <div className="table-wrapper">
                    <table>
                      <thead>
                        <tr>
                          <th>Date</th>
                          <th>Humidity ({units.humidity})</th>
                          <th>Pressure ({units.pressure})</th>
                          <th>Temperature ({units.temperature})</th>
                          <th>Wind Speed ({units.wind_speed})</th>
                        </tr>
                      </thead>
                      <tbody>
                        {dailyRecords.map((day) => (
                          <tr
                            key={day.date}
                            className={
                              day.date === selectedDate ? "highlight-row" : ""
                            }
                          >
                            <td>
                              {day.date}
                              {day.date === selectedDate && (
                                <span className="selected-tag">Selected</span>
                              )}
                            </td>
                            <td>{formatMetric(day.humidity_avg)}</td>
                            <td>{formatMetric(day.pressure_avg)}</td>
                            <td>{formatMetric(day.temperature_avg)}</td>
                            <td>{formatMetric(day.wind_speed_avg)}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </>
              )}
            </>
          )}
        </section>
      </main>

      <AboutSection />
      <Footer />
    </div>
  );
}
