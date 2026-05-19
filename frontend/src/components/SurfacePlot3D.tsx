import { useEffect, useRef } from "react";
import Plotly from "plotly.js-dist-min";
import type { SurfaceData } from "../types";

interface SurfacePlot3DProps {
  data: SurfaceData | null;
  loading: boolean;
  error: string | null;
}

function reshapePoints(
  strikes: number[],
  maturities: number[],
  points: { strike: number; maturity: number; price: number | null }[],
): (number | null)[][] {
  const lookup = new Map<string, number | null>();
  for (const p of points) {
    lookup.set(`${p.strike.toFixed(4)}:${p.maturity.toFixed(4)}`, p.price);
  }

  // Build z-matrix: rows = maturities, cols = strikes
  const z: (number | null)[][] = [];
  for (const t of maturities) {
    const row: (number | null)[] = [];
    for (const k of strikes) {
      row.push(lookup.get(`${k.toFixed(4)}:${t.toFixed(4)}`) ?? null);
    }
    z.push(row);
  }
  return z;
}

export default function SurfacePlot3D({ data, loading, error }: SurfacePlot3DProps) {
  const containerRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!containerRef.current || !data || data.points.length === 0) return;

    const zMatrix = reshapePoints(data.strikes, data.maturities, data.points);

    // Use `as Plotly.Data` to bypass strict union types on PlotData
    const trace = {
      type: "surface" as const,
      x: data.strikes,
      y: data.maturities,
      z: zMatrix,
      colorscale: [
        [0, "#0d2818"],
        [0.2, "#0a3d1a"],
        [0.4, "#1b5e20"],
        [0.6, "#2e7d32"],
        [0.8, "#43a047"],
        [1, "#00e676"],
      ] as Array<[number, string]>,
      contours: {
        z: {
          show: true,
          usecolormap: true,
          highlightcolor: "rgba(0,230,118,0.4)",
          project: { z: true },
        },
      },
      lighting: {
        ambient: 0.5,
        diffuse: 0.7,
        specular: 0.3,
        roughness: 0.6,
      },
      lightposition: {
        x: 100,
        y: 200,
        z: 300,
      },
    } as Plotly.Data;

    const layout: Partial<Plotly.Layout> = {
      autosize: true,
      margin: { l: 50, r: 20, t: 10, b: 50 },
      paper_bgcolor: "rgba(0,0,0,0)",
      plot_bgcolor: "rgba(0,0,0,0)",
      font: {
        family: "'JetBrains Mono', monospace",
        size: 9,
        color: "#525268",
      },
      scene: {
        xaxis: {
          title: { text: "Strike" },
          gridcolor: "#1e1e2a",
          zerolinecolor: "#1e1e2a",
          backgroundcolor: "rgba(0,0,0,0)",
        },
        yaxis: {
          title: { text: "Maturity (yr)" },
          gridcolor: "#1e1e2a",
          zerolinecolor: "#1e1e2a",
          backgroundcolor: "rgba(0,0,0,0)",
        },
        zaxis: {
          title: { text: "Price" },
          gridcolor: "#1e1e2a",
          zerolinecolor: "#1e1e2a",
          backgroundcolor: "rgba(0,0,0,0)",
        },
        camera: {
          eye: { x: 1.5, y: -2.0, z: 1.2 },
        },
        bgcolor: "rgba(0,0,0,0)",
      },
      hoverlabel: {
        bgcolor: "#111118",
        bordercolor: "#1e1e2a",
        font: { family: "'JetBrains Mono', monospace", size: 10, color: "#e5e7eb" },
      },
    };

    const config: Partial<Plotly.Config> = {
      displayModeBar: true,
      modeBarButtonsToRemove: [
        "sendDataToCloud",
        "autoScale2d",
        "hoverClosestCartesian",
        "hoverCompareCartesian",
        "toggleSpikelines",
      ],
      displaylogo: false,
      responsive: true,
    };

    Plotly.newPlot(containerRef.current, [trace], layout, config);

    return () => {
      if (containerRef.current) {
        Plotly.purge(containerRef.current);
      }
    };
  }, [data]);

  if (loading) {
    return (
      <div className="flex items-center justify-center h-full">
        <div className="flex items-center gap-2 text-terminal-muted">
          <svg className="animate-spin h-4 w-4" viewBox="0 0 24 24">
            <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="3" fill="none" />
            <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z" />
          </svg>
          <span className="text-xs font-mono">Computing surface...</span>
        </div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="flex items-center justify-center h-full">
        <span className="text-xs font-mono text-trade-red">{error}</span>
      </div>
    );
  }

  if (!data || data.points.length === 0) {
    return (
      <div className="flex items-center justify-center h-full text-terminal-muted text-xs font-mono">
        Set surface params and compute
      </div>
    );
  }

  return (
    <div ref={containerRef} className="w-full h-full" />
  );
}
