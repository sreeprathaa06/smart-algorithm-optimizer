import { CloudRain, Droplets, Sun } from "lucide-react";

export default function Hero() {
  return (
    <section id="home" className="hero">
      <div className="container hero-grid">
        <div className="hero-copy">
          <span className="hero-pill">Tamil Nadu Farmer Assistant</span>
          <h1>Smart Irrigation for a Better Harvest.</h1>
          <p>
            Check local weather conditions and make informed irrigation decisions.
            Select your village, town, or district to fetch real weather data
            automatically.
          </p>
          <a href="#weather" className="btn btn-primary">
            Check Weather
          </a>
        </div>

        <div className="hero-visual" aria-hidden="true">
          <div className="visual-sky">
            <Sun className="visual-sun" size={44} />
            <CloudRain className="visual-cloud" size={56} />
          </div>
          <div className="visual-stats">
            <div>
              <Droplets size={20} />
              <span>Auto Weather Sync</span>
            </div>
            <div>
              <CloudRain size={20} />
              <span>ML Rain Insights</span>
            </div>
          </div>
          <div className="visual-hills">
            <div className="hill hill-back" />
            <div className="hill hill-front" />
          </div>
        </div>
      </div>
    </section>
  );
}
