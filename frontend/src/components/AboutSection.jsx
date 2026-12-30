import { Cpu, Layers, MapPin, Sprout } from "lucide-react";

export default function AboutSection() {
  const items = [
    {
      icon: Cpu,
      title: "Random Forest Rain Prediction",
      text: "A trained Random Forest model is used to predict whether rain is expected (YES or NO) from real weather features.",
    },
    {
      icon: Layers,
      title: "K-Means Weather Clustering",
      text: "K-Means is designed as a separate model to group similar weather patterns once its model artifact is available.",
    },
    {
      icon: MapPin,
      title: "Automatic Weather Retrieval",
      text: "Farmers simply pick a location and date—weather values are fetched automatically from the backend API.",
    },
    {
      icon: Sprout,
      title: "Better Irrigation Decisions",
      text: "Combining weather insights with rain estimates helps reduce water waste and support healthier crops.",
    },
  ];

  return (
    <section id="about" className="about-section">
      <div className="container">
        <h2>About Smart Irrigation</h2>
        <div className="about-grid">
          {items.map(({ icon: Icon, title, text }) => (
            <article key={title} className="card about-card">
              <span className="about-icon" aria-hidden="true">
                <Icon size={22} />
              </span>
              <h3>{title}</h3>
              <p className="muted-text">{text}</p>
            </article>
          ))}
        </div>
      </div>
    </section>
  );
}
