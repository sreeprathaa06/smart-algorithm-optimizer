import { Menu, Sprout, X } from "lucide-react";
import { useState } from "react";

export default function Header() {
  const [menuOpen, setMenuOpen] = useState(false);

  const navLinks = [
    { label: "Home", href: "#home" },
    { label: "Weather", href: "#weather" },
    { label: "Prediction", href: "#prediction" },
    { label: "About", href: "#about" },
  ];

  return (
    <header className="site-header">
      <div className="container header-inner">
        <a href="#home" className="brand">
          <span className="brand-icon" aria-hidden="true">
            <Sprout size={22} />
          </span>
          <div>
            <span className="brand-name">Smart Irrigation</span>
            <span className="brand-tagline">
              Make smarter irrigation decisions with weather insights.
            </span>
          </div>
        </a>

        <button
          type="button"
          className="menu-toggle"
          aria-label="Toggle navigation"
          aria-expanded={menuOpen}
          onClick={() => setMenuOpen((prev) => !prev)}
        >
          {menuOpen ? <X size={22} /> : <Menu size={22} />}
        </button>

        <nav className={`nav-links ${menuOpen ? "open" : ""}`} aria-label="Main navigation">
          {navLinks.map((link) => (
            <a
              key={link.href}
              href={link.href}
              onClick={() => setMenuOpen(false)}
            >
              {link.label}
            </a>
          ))}
        </nav>
      </div>
    </header>
  );
}
