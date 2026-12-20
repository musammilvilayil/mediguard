import { Component } from "react";

/** Shows a way out when a part of the page breaks, instead of an empty screen. */
export default class Caught extends Component {
  state = { broken: false };

  static getDerivedStateFromError() {
    return { broken: true };
  }

  render() {
    if (!this.state.broken) return this.props.children;
    return (
      <div className="note note-error" role="alert">
        <p>{this.props.message}</p>
        <button className="button" type="button" onClick={() => window.location.reload()}>
          Reload the page
        </button>
      </div>
    );
  }
}
