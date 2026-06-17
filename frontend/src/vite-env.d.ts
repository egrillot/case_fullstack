/// <reference types="vite/client" />

declare module "*.svg" {
  const src: string;
  export default src;
}

declare module "*.png" {
  const src: string;
  export default src;
}

// The minified Plotly dist ships no types of its own; it exposes the same API
// as plotly.js (whose types come via @types/plotly.js, a react-plotly.js dep).
declare module "plotly.js-dist-min" {
  import Plotly from "plotly.js";
  export = Plotly;
}

// react-plotly.js's factory entry point has no bundled types.
declare module "react-plotly.js/factory" {
  import * as Plotly from "plotly.js";
  import { Component } from "react";
  import { PlotParams } from "react-plotly.js";
  export default function createPlotlyComponent(
    plotly: typeof Plotly,
  ): new () => Component<PlotParams>;
}
