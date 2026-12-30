import { AlertTriangle, CloudRain, Loader2, Sun } from "lucide-react";

export default function PredictionCard({
  canPredict,
  predicting,
  predictionResult,
  predictionError,
  onPredict,
}) {
  const isYes = predictionResult?.prediction === "YES";

  return (
    <section id="prediction" className="card prediction-card">
      <div className="card-header">
        <h2>Rain Tomorrow Prediction</h2>
        <span className="badge">Random Forest</span>
      </div>

      <p className="muted-text">
        Predict whether rain is expected using the selected date&apos;s retrieved
        Humidity, Pressure, Temperature, and Wind Speed.
      </p>

      <div className="prediction-box">
        {!predictionResult && !predictionError && !predicting && (
          <div className="prediction-idle">
            <CloudRain size={36} className="icon-muted" />
            <p className="muted-text">
              {canPredict
                ? "Weather details are ready. Click below to check the rain forecast."
                : "Select a location and fetch weather details first to enable prediction."}
            </p>
          </div>
        )}

        {predicting && (
          <div className="prediction-idle">
            <Loader2 size={32} className="spin icon-primary" />
            <p className="muted-text">Requesting prediction from backend...</p>
          </div>
        )}

        {predictionError && !predicting && (
          <div className="prediction-error-box" role="alert">
            <AlertTriangle size={24} />
            <p>{predictionError}</p>
          </div>
        )}

        {predictionResult && !predicting && (
          <div className={`prediction-result ${isYes ? "rain-yes" : "rain-no"}`}>
            {isYes ? <CloudRain size={38} /> : <Sun size={38} />}
            <div>
              <span className="prediction-label">Rain Expected</span>
              <strong className="prediction-value">
                {predictionResult.prediction}
              </strong>
              <p className="prediction-message">{predictionResult.message}</p>
            </div>
          </div>
        )}
      </div>

      <button
        type="button"
        className="btn btn-primary full-width"
        disabled={!canPredict || predicting}
        onClick={onPredict}
      >
        {predicting ? "Predicting..." : "Predict Rain"}
      </button>

      <p className="disclaimer">
        Weather predictions are estimates. Check field conditions before irrigation.
      </p>
    </section>
  );
}
