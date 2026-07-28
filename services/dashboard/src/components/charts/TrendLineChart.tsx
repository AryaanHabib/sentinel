"use client";

import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

export interface TrendPoint {
  x: string;
  value: number;
  /** Pre-formatted for the tooltip; computed server-side so this component
   * never needs a formatter function passed across the server/client
   * boundary (functions aren't serializable as React Server Component props).
   */
  label: string;
}

export type TrendUnit = "usd" | "ms";

interface TrendLineChartProps {
  data: TrendPoint[];
  color: string;
  unit: TrendUnit;
}

function yTick(unit: TrendUnit, value: number): string {
  if (unit === "usd") return `$${value.toFixed(3)}`;
  return value >= 1000 ? `${(value / 1000).toFixed(1)}s` : `${value}ms`;
}

function EndpointDot(props: {
  cx?: number;
  cy?: number;
  index?: number;
  color: string;
  lastIndex: number;
}) {
  const { cx, cy, index, color, lastIndex } = props;
  if (cx == null || cy == null || index !== lastIndex) return null;
  return (
    <g>
      <circle cx={cx} cy={cy} r={6} fill={color} stroke="#0f172a" strokeWidth={2} />
    </g>
  );
}

function ChartTooltip({
  active,
  payload,
  color,
}: {
  active?: boolean;
  payload?: Array<{ payload: TrendPoint }>;
  color: string;
}) {
  if (!active || !payload || payload.length === 0) return null;
  const point = payload[0].payload;
  return (
    <div className="rounded-lg border border-white/10 bg-slate-900/95 px-3 py-2 shadow-lg backdrop-blur">
      <p className="text-xs text-slate-400">{point.x}</p>
      <p className="mt-0.5 flex items-center gap-1.5 text-sm font-semibold text-slate-50">
        <span className="inline-block h-0.5 w-3 rounded-full" style={{ backgroundColor: color }} />
        {point.label}
      </p>
    </div>
  );
}

export default function TrendLineChart({ data, color, unit }: TrendLineChartProps) {
  const gradientId = `trend-gradient-${color.replace("#", "")}`;
  const lastIndex = data.length - 1;

  if (data.length === 0) {
    return (
      <div className="flex h-56 items-center justify-center text-sm text-slate-500">
        No completed eval runs yet.
      </div>
    );
  }

  return (
    <div className="h-56 w-full">
      <ResponsiveContainer width="100%" height="100%">
        <AreaChart data={data} margin={{ top: 12, right: 16, bottom: 0, left: 0 }}>
          <defs>
            <linearGradient id={gradientId} x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor={color} stopOpacity={0.22} />
              <stop offset="100%" stopColor={color} stopOpacity={0} />
            </linearGradient>
          </defs>
          <CartesianGrid vertical={false} stroke="#2c2c2a" strokeOpacity={0.6} />
          <XAxis
            dataKey="x"
            tick={{ fill: "#898781", fontSize: 12 }}
            axisLine={{ stroke: "#383835" }}
            tickLine={false}
          />
          <YAxis
            tick={{ fill: "#898781", fontSize: 12 }}
            axisLine={false}
            tickLine={false}
            width={56}
            tickFormatter={(value: number) => yTick(unit, value)}
          />
          <Tooltip
            content={<ChartTooltip color={color} />}
            cursor={{ stroke: "#52514e", strokeWidth: 1 }}
          />
          <Area
            type="monotone"
            dataKey="value"
            stroke={color}
            strokeWidth={2}
            fill={`url(#${gradientId})`}
            isAnimationActive={false}
            activeDot={{ r: 6, fill: color, stroke: "#0f172a", strokeWidth: 2 }}
            dot={(props: { cx?: number; cy?: number; index?: number }) => (
              <EndpointDot key={props.index} {...props} color={color} lastIndex={lastIndex} />
            )}
          />
        </AreaChart>
      </ResponsiveContainer>
    </div>
  );
}
