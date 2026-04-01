"""Chart generation service — produces JSON data and base64-encoded PNG images."""
import base64
import io
import logging
from typing import Any, Dict, List, Optional

logger = logging.getLogger("dbai.charts")

# Supported chart types
CHART_TYPES = {"bar", "line", "pie", "area", "donut", "scatter"}


def _import_matplotlib():
    try:
        import matplotlib
        matplotlib.use("Agg")  # Non-interactive backend
        import matplotlib.pyplot as plt
        import matplotlib.ticker as ticker
        return plt, ticker
    except ImportError as e:
        raise ImportError(f"matplotlib is required for chart rendering: {e}")


def generate_chart(
    chart_type: str,
    data: List[Dict[str, Any]],
    config: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Generate a chart from data.

    Args:
        chart_type: One of bar, line, pie, area, donut, scatter
        data: List of data points. Each dict should have 'label' (str) and 'value' (float).
              For multi-series: list of {'label': str, 'values': {series_name: float}}
        config: Optional config dict:
            title (str), x_label (str), y_label (str), colors (list),
            width (int, inches), height (int, inches)

    Returns:
        Dict with:
            json_data: structured data for frontend rendering
            image_base64: base64-encoded PNG image
            chart_type: echoed chart type
    """
    if chart_type not in CHART_TYPES:
        raise ValueError(f"Unsupported chart type '{chart_type}'. Choose from: {', '.join(sorted(CHART_TYPES))}")

    config = config or {}
    title = config.get("title", "")
    x_label = config.get("x_label", "")
    y_label = config.get("y_label", "")
    colors = config.get("colors", ["#3B82F6", "#10B981", "#F59E0B", "#EF4444", "#8B5CF6", "#06B6D4"])
    width = config.get("width", 10)
    height = config.get("height", 6)

    plt, tick = _import_matplotlib()
    import numpy as np

    fig, ax = plt.subplots(figsize=(width, height))
    fig.patch.set_facecolor("#0F172A")
    ax.set_facecolor("#1E293B")
    ax.tick_params(colors="#CBD5E1")
    ax.xaxis.label.set_color("#94A3B8")
    ax.yaxis.label.set_color("#94A3B8")
    ax.title.set_color("#F1F5F9")
    for spine in ax.spines.values():
        spine.set_edgecolor("#334155")

    labels = [str(d.get("label", i)) for i, d in enumerate(data)]
    values = [float(d.get("value", d.get("y", 0))) for d in data]

    if chart_type == "bar":
        x_pos = range(len(labels))
        bar_colors = [colors[i % len(colors)] for i in range(len(labels))]
        ax.bar(x_pos, values, color=bar_colors, width=0.6, edgecolor="#1E293B")
        ax.set_xticks(x_pos)
        ax.set_xticklabels(labels, rotation=30, ha="right", color="#CBD5E1")
        ax.set_ylabel(y_label or "Value", color="#94A3B8")
        ax.set_xlabel(x_label or "Category", color="#94A3B8")
        ax.yaxis.set_major_formatter(tick.FuncFormatter(lambda v, _: f"{v:,.0f}"))
        ax.grid(axis="y", color="#334155", alpha=0.5, linestyle="--")

    elif chart_type in ("line", "area"):
        x_pos = range(len(labels))
        ax.plot(x_pos, values, color=colors[0], linewidth=2.5, marker="o", markersize=5)
        if chart_type == "area":
            ax.fill_between(x_pos, values, alpha=0.3, color=colors[0])
        ax.set_xticks(x_pos)
        ax.set_xticklabels(labels, rotation=30, ha="right", color="#CBD5E1")
        ax.set_ylabel(y_label or "Value", color="#94A3B8")
        ax.set_xlabel(x_label or "Category", color="#94A3B8")
        ax.yaxis.set_major_formatter(tick.FuncFormatter(lambda v, _: f"{v:,.0f}"))
        ax.grid(color="#334155", alpha=0.5, linestyle="--")

    elif chart_type in ("pie", "donut"):
        pie_colors = [colors[i % len(colors)] for i in range(len(labels))]
        wedges, texts, autotexts = ax.pie(
            values, labels=labels, autopct="%1.1f%%",
            colors=pie_colors, startangle=90,
            textprops={"color": "#CBD5E1", "fontsize": 9},
            wedgeprops={"edgecolor": "#0F172A", "linewidth": 1.5},
        )
        for at in autotexts:
            at.set_color("#F1F5F9")
        if chart_type == "donut":
            centre_circle = plt.Circle((0, 0), 0.65, fc="#1E293B")
            ax.add_artist(centre_circle)
        ax.axis("equal")

    elif chart_type == "scatter":
        x_vals = [float(d.get("x", i)) for i, d in enumerate(data)]
        scatter_colors = [colors[i % len(colors)] for i in range(len(data))]
        ax.scatter(x_vals, values, c=scatter_colors, s=80, edgecolors="#1E293B", linewidth=0.5)
        ax.set_ylabel(y_label or "Y", color="#94A3B8")
        ax.set_xlabel(x_label or "X", color="#94A3B8")
        ax.grid(color="#334155", alpha=0.5, linestyle="--")

    if title:
        ax.set_title(title, color="#F1F5F9", fontsize=13, fontweight="bold", pad=12)

    plt.tight_layout()

    buf = io.BytesIO()
    plt.savefig(buf, format="png", dpi=120, bbox_inches="tight", facecolor=fig.get_facecolor())
    plt.close(fig)
    buf.seek(0)
    image_base64 = base64.b64encode(buf.read()).decode("utf-8")

    # Build structured JSON data for frontend rendering
    json_data = {
        "type": chart_type,
        "title": title,
        "labels": labels,
        "datasets": [
            {
                "label": y_label or "Value",
                "data": values,
                "backgroundColor": colors[: len(values)],
            }
        ],
        "x_label": x_label,
        "y_label": y_label,
    }

    logger.info(f"Chart generated: type={chart_type}, points={len(data)}, size={len(image_base64)} bytes")
    return {
        "chart_type": chart_type,
        "json_data": json_data,
        "image_base64": image_base64,
    }
