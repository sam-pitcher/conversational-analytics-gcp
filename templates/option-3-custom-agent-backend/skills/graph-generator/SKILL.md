---
name: graph-generator
description: Generates interactive Apache ECharts and Vega-Lite JSON chart configurations from structured analytical data.
---

# Graph Generator Skill (Apache ECharts & Vega-Lite)

Use this skill whenever the user asks for a chart, graph, trendline, breakdown visualization, or visual comparison.

## 1. Choosing the Right Chart Type
- **Time-Series / Trends (`line` or `area`)**: Use when the X-axis is a temporal dimension (`DATE`, `TIMESTAMP`, `YEAR_MONTH`).
- **Categorical Comparisons (`bar`)**: Use when comparing discrete categories (e.g., Top 10 brands, revenue by country). Sort bars descending by metric value.
- **Part-to-Whole (`pie` or `donut`)**: Only use when there are $\le 6$ categories that sum to 100% of a meaningful total.
- **Multi-Metric / Dual-Axis (`bar` + `line`)**: Use when plotting volume (e.g., `order_count` as bars) alongside a rate or average (e.g., `aov_eur` as a line on `yAxisIndex: 1`).

## 2. Apache ECharts JSON Schema Requirements
Always return a valid, self-contained JSON object compatible with `echarts.init(dom).setOption(option)`:
1. Include `title.text` and `title.subtext` (citing the metric unit and date range).
2. Include `tooltip: {"trigger": "axis"}` (or `"item"` for pie charts).
3. Include `grid: {"left": "3%", "right": "4%", "bottom": "3%", "containLabel": true}` so axis labels are never clipped.
4. Populate `xAxis.data` and `series[].data` directly from the verified SQL result rows—never fabricate numbers.

### Canonical Apache ECharts Example
```json
{
  "title": {
    "text": "Monthly Net Revenue (EUR)",
    "subtext": "Source: curated_analytics.orders (Completed, Non-Returned)"
  },
  "tooltip": { "trigger": "axis" },
  "legend": { "data": ["Net Revenue (EUR)"] },
  "grid": { "left": "3%", "right": "4%", "bottom": "3%", "containLabel": true },
  "xAxis": {
    "type": "category",
    "data": ["2025-01", "2025-02", "2025-03"]
  },
  "yAxis": { "type": "value" },
  "series": [
    {
      "name": "Net Revenue (EUR)",
      "type": "bar",
      "data": [142500.50, 158920.00, 174310.25]
    }
  ]
}
```
