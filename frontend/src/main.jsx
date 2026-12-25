import React from "react";
import { createRoot } from "react-dom/client";
import App from "./App.jsx";
import "./styles.css";
class Recovery extends React.Component {
  state = { failed: false, message: "" };
  static getDerivedStateFromError(error) {
    return { failed: true, message: String(error?.message || error) };
  }
  componentDidCatch(error) {
    console.error("Twiggy view error", error);
  }
  render() {
    return this.state.failed ? (
      <main className="main">
        <h1>Let’s get you back to your meal.</h1>
        <p>This view could not load. Your saved cart and orders are safe.</p>
        <details>
          <summary>Technical details / तकनीकी जानकारी</summary>
          <pre>{this.state.message}</pre>
        </details>
        <button
          className="primary"
          onClick={() => this.setState({ failed: false })}
        >
          Back to home / वापस जाएँ
        </button>
      </main>
    ) : (
      <App />
    );
  }
}
createRoot(document.getElementById("root")).render(<Recovery />);
