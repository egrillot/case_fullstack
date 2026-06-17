import { useMemo } from "react";
import Plotly from "plotly.js-dist-min";
import createPlotlyComponent from "react-plotly.js/factory";

// Bind react-plotly to the smaller dist bundle (the default import pulls the
// full ~5MB build). Created once at module load.
const Plot = createPlotlyComponent(Plotly);

interface PlotlyFigureProps {
  /** Plotly figure JSON (a string) produced by the agent's visualize tool. */
  figureJson: string;
}

/**
 * Render an interactive Plotly chart from the agent's figure JSON. Styled to sit
 * inside a glass chat bubble: transparent background, responsive width, the
 * mode bar hidden until hover.
 */
export default function PlotlyFigure({ figureJson }: PlotlyFigureProps) {
  const fig = useMemo(() => {
    try {
      return JSON.parse(figureJson) as { data: unknown[]; layout: object };
    } catch {
      return null;
    }
  }, [figureJson]);

  if (!fig) {
    return (
      <div className="rounded-xl bg-white/5 p-3 text-xs text-white/50">
        Could not render figure.
      </div>
    );
  }

  return (
    <div className="overflow-hidden rounded-xl bg-white/95 p-1 shadow-lg shadow-black/20">
      <Plot
        data={fig.data as Plotly.Data[]}
        layout={{
          ...(fig.layout as Partial<Plotly.Layout>),
          autosize: true,
          margin: { t: 40, r: 16, b: 40, l: 48, ...((fig.layout as { margin?: object })?.margin ?? {}) },
        }}
        config={{ responsive: true, displaylogo: false, displayModeBar: "hover" }}
        useResizeHandler
        style={{ width: "100%", height: "360px" }}
      />
    </div>
  );
}
