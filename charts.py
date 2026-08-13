"""Plotly chart library with dark theme, responsive layout, and export support."""

from typing import Any, Optional

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

DARK_TEMPLATE = "plotly_dark"
COLOR_EASY = "#00b894"
COLOR_MEDIUM = "#fdcb6e"
COLOR_HARD = "#d63031"
COLOR_PRIMARY = "#6c5ce7"
COLOR_SECONDARY = "#00cec9"


def _apply_dark_layout(fig: go.Figure, title: str, height: int = 450) -> go.Figure:
    """Apply consistent dark-theme layout."""
    fig.update_layout(
        title=dict(text=title, x=0.5, xanchor="center"),
        template=DARK_TEMPLATE,
        height=height,
        margin=dict(l=40, r=40, t=60, b=40),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Inter, sans-serif", size=13),
        hoverlabel=dict(bgcolor="#2d3436", font_size=13),
        autosize=True,
    )
    return fig


def difficulty_donut(
    easy: int,
    medium: int,
    hard: int,
    title: str = "Difficulty Breakdown",
) -> go.Figure:
    """Create Easy/Medium/Hard solved distribution donut chart."""
    labels = ["Easy", "Medium", "Hard"]
    values = [easy, medium, hard]
    colors = [COLOR_EASY, COLOR_MEDIUM, COLOR_HARD]

    fig = go.Figure(data=[go.Pie(
        labels=labels,
        values=values,
        hole=0.55,
        marker=dict(colors=colors, line=dict(color="#1e1e2e", width=2)),
        textinfo="label+percent",
        hovertemplate="<b>%{label}</b><br>Solved: %{value}<br>%{percent}<extra></extra>",
    )])
    return _apply_dark_layout(fig, title)


def class_comparison_bar(
    df: pd.DataFrame,
    metric: str = "total_solved",
    title: str = "Class Performance Comparison",
) -> go.Figure:
    """Bar chart comparing classes by a metric."""
    if df.empty:
        fig = go.Figure()
        fig.add_annotation(text="No data available", showarrow=False)
        return _apply_dark_layout(fig, title)

    agg = df.groupby("class_id")[metric].mean().reset_index()
    agg.columns = ["class_id", "avg_value"]

    fig = px.bar(
        agg,
        x="class_id",
        y="avg_value",
        color="class_id",
        labels={"class_id": "Class", "avg_value": f"Avg {metric.replace('_', ' ').title()}"},
    )
    fig.update_traces(
        hovertemplate="<b>%{x}</b><br>Avg: %{y:.1f}<extra></extra>",
    )
    fig.update_layout(showlegend=False)
    return _apply_dark_layout(fig, title)


def solved_vs_rating_scatter(
    df: pd.DataFrame,
    title: str = "Solved vs Contest Rating",
) -> go.Figure:
    """Scatter plot of total solved vs contest rating."""
    if df.empty:
        fig = go.Figure()
        fig.add_annotation(text="No data available", showarrow=False)
        return _apply_dark_layout(fig, title)

    plot_df = df[df["status"] == "Active"].copy()
    fig = px.scatter(
        plot_df,
        x="total_solved",
        y="contest_rating",
        color="class_id",
        hover_data=["student_name", "leetcode_username"],
        size="total_solved",
        size_max=20,
    )
    fig.update_traces(
        hovertemplate=(
            "<b>%{customdata[0]}</b><br>"
            "Handle: %{customdata[1]}<br>"
            "Solved: %{x}<br>"
            "Rating: %{y}<extra></extra>"
        ),
    )
    fig.update_layout(
        xaxis_title="Total Solved",
        yaxis_title="Contest Rating",
    )
    return _apply_dark_layout(fig, title, height=500)


def percentile_box_plot(
    df: pd.DataFrame,
    title: str = "Performance Percentile Distribution",
) -> go.Figure:
    """Box plot of total_solved by class."""
    if df.empty:
        fig = go.Figure()
        fig.add_annotation(text="No data available", showarrow=False)
        return _apply_dark_layout(fig, title)

    plot_df = df[df["status"] == "Active"]
    fig = px.box(
        plot_df,
        x="class_id",
        y="total_solved",
        color="class_id",
        points="outliers",
    )
    fig.update_traces(
        hovertemplate="Class: %{x}<br>Solved: %{y}<extra></extra>",
    )
    fig.update_layout(showlegend=False, yaxis_title="Total Solved")
    return _apply_dark_layout(fig, title)


def leaderboard_bar(
    df: pd.DataFrame,
    metric: str = "total_solved",
    top_n: int = 10,
    title: str = "Top Performers",
) -> go.Figure:
    """Horizontal bar chart for leaderboard."""
    if df.empty:
        fig = go.Figure()
        fig.add_annotation(text="No data available", showarrow=False)
        return _apply_dark_layout(fig, title)

    top = df.nlargest(top_n, metric)
    fig = px.bar(
        top,
        y="student_name",
        x=metric,
        orientation="h",
        color=metric,
        color_continuous_scale="Viridis",
    )
    fig.update_layout(
        yaxis=dict(categoryorder="total ascending"),
        showlegend=False,
        coloraxis_showscale=False,
    )
    fig.update_traces(
        hovertemplate="<b>%{y}</b><br>%{x}<extra></extra>",
    )
    return _apply_dark_layout(fig, title)


def kpi_sparkline(
    values: list[float],
    title: str = "",
) -> go.Figure:
    """Minimal sparkline chart for KPI cards."""
    fig = go.Figure(data=go.Scatter(
        y=values,
        mode="lines",
        line=dict(color=COLOR_PRIMARY, width=2),
        fill="tozeroy",
        fillcolor="rgba(108, 92, 231, 0.2)",
    ))
    fig.update_layout(
        template=DARK_TEMPLATE,
        height=80,
        margin=dict(l=0, r=0, t=0, b=0),
        xaxis=dict(visible=False),
        yaxis=dict(visible=False),
        showlegend=False,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
    )
    return fig


def compute_statistics(df: pd.DataFrame) -> dict[str, Any]:
    """Compute statistical metrics for analytics."""
    active = df[df["status"] == "Active"] if not df.empty else df
    if active.empty:
        return {
            "count": 0,
            "mean": 0,
            "median": 0,
            "p25": 0,
            "p50": 0,
            "p75": 0,
            "p90": 0,
            "active_ratio": 0,
            "easy_ratio": 0,
            "medium_ratio": 0,
            "hard_ratio": 0,
        }

    solved = active["total_solved"].astype(float)
    total_easy = active["easy_solved"].sum()
    total_medium = active["medium_solved"].sum()
    total_hard = active["hard_solved"].sum()
    total_all = total_easy + total_medium + total_hard or 1

    all_count = len(df)
    active_count = len(active)

    return {
        "count": active_count,
        "mean": round(solved.mean(), 1),
        "median": round(solved.median(), 1),
        "p25": round(solved.quantile(0.25), 1),
        "p50": round(solved.quantile(0.50), 1),
        "p75": round(solved.quantile(0.75), 1),
        "p90": round(solved.quantile(0.90), 1),
        "active_ratio": round(active_count / all_count, 2) if all_count else 0,
        "easy_ratio": round(total_easy / total_all, 2),
        "medium_ratio": round(total_medium / total_all, 2),
        "hard_ratio": round(total_hard / total_all, 2),
    }


def export_figure_png(fig: go.Figure) -> Optional[bytes]:
    """Export figure to PNG bytes."""
    try:
        return fig.to_image(format="png", width=1200, height=700, scale=2)
    except Exception:
        return None
