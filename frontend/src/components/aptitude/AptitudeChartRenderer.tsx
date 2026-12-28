import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { AptitudeChartSpec } from "../../api/aptitudeTypes";

const CHART_COLORS = ["#B08D57", "#4F6F5A", "#64748B", "#C57B57"];

export function AptitudeChartRenderer({ spec }: { spec: AptitudeChartSpec }) {
  return (
    <div className="rounded-xl border border-[var(--border)] bg-[var(--surface)]/60 p-4 space-y-3">
      <div className="font-mono text-[11px] uppercase tracking-wider text-[var(--text-secondary)]">
        {spec.title}
      </div>

      {spec.chart_type === "table" && (
        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse text-xs">
            <thead>
              <tr className="border-b border-[var(--border)] text-[var(--text-secondary)]">
                <th className="py-2 pr-4 font-mono">Category</th>
                {spec.series.map((s) => (
                  <th key={s.key} className="py-2 px-3 font-mono">{s.label}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {spec.data.map((row, idx) => (
                <tr key={idx} className="border-b border-[var(--border)]/50">
                  <td className="py-2 pr-4 text-[var(--text-primary)]">{String(row[spec.x_key] ?? "")}</td>
                  {spec.series.map((s) => (
                    <td key={s.key} className="py-2 px-3 font-mono text-[var(--text-primary)]">
                      {String(row[s.key] ?? "")}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {spec.chart_type === "bar" && (
        <div className="h-56 w-full">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={spec.data}>
              <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" />
              <XAxis dataKey={spec.x_key} stroke="var(--text-secondary)" fontSize={12} />
              <YAxis stroke="var(--text-secondary)" fontSize={12} />
              <Tooltip />
              {spec.series.map((s, idx) => (
                <Bar key={s.key} dataKey={s.key} name={s.label} fill={CHART_COLORS[idx % CHART_COLORS.length]} radius={[4, 4, 0, 0]} />
              ))}
            </BarChart>
          </ResponsiveContainer>
        </div>
      )}

      {spec.chart_type === "line" && (
        <div className="h-56 w-full">
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={spec.data}>
              <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" />
              <XAxis dataKey={spec.x_key} stroke="var(--text-secondary)" fontSize={12} />
              <YAxis stroke="var(--text-secondary)" fontSize={12} />
              <Tooltip />
              {spec.series.map((s, idx) => (
                <Line key={s.key} type="monotone" dataKey={s.key} name={s.label} stroke={CHART_COLORS[idx % CHART_COLORS.length]} strokeWidth={2} />
              ))}
            </LineChart>
          </ResponsiveContainer>
        </div>
      )}

      {spec.chart_type === "pie" && (
        <div className="h-56 w-full">
          <ResponsiveContainer width="100%" height="100%">
            <PieChart>
              <Pie
                data={spec.data}
                dataKey={spec.series[0]?.key ?? "value"}
                nameKey={spec.x_key}
                cx="50%"
                cy="50%"
                outerRadius={78}
                label
              >
                {spec.data.map((_entry, idx) => (
                  <Cell key={idx} fill={CHART_COLORS[idx % CHART_COLORS.length]} />
                ))}
              </Pie>
              <Tooltip />
            </PieChart>
          </ResponsiveContainer>
        </div>
      )}
    </div>
  );
}
