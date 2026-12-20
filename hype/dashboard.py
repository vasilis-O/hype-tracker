"""Build a single self-contained HTML dashboard (open it in any browser)."""

import html

import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

BLUE, ORANGE, GREY = "#257de0", "#f47230", "#9c9c9c"
TEXT, TEXT2, GRID = "#191919", "#666666", "#ececec"

LAYOUT = dict(
    template="plotly_white",
    font=dict(family="-apple-system, Segoe UI, Helvetica, Arial", size=13, color=TEXT),
    margin=dict(l=60, r=30, t=50, b=50),
    hovermode="x unified",
    legend=dict(orientation="h", y=1.08, x=0),
    height=420,
)


def _axes(fig):
    fig.update_xaxes(gridcolor=GRID, linecolor="#cccccc", zeroline=False)
    fig.update_yaxes(gridcolor=GRID, linecolor="#cccccc", zerolinecolor="#bbbbbb")
    return fig


def hype_curve(paths: pd.DataFrame) -> go.Figure:
    mean, med = paths.mean(axis=1) * 100, paths.median(axis=1) * 100
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=paths.index, y=mean, name="Average", line=dict(color=BLUE, width=2),
                             hovertemplate="%{y:.1f}%"))
    fig.add_trace(go.Scatter(x=paths.index, y=med, name="Median (typical stock)",
                             line=dict(color=ORANGE, width=2), hovertemplate="%{y:.1f}%"))
    fig.add_vline(x=0, line=dict(color=GREY, dash="dot"))
    fig.add_annotation(x=0, y=1, yref="paper", text="Spike day", showarrow=False,
                       xanchor="left", font=dict(color=TEXT2))
    fig.update_layout(**LAYOUT, title=f"The hype curve: price around {paths.shape[1]} spikes "
                      "(% vs spike-day close)",
                      xaxis_title="Trading days from spike", yaxis_ticksuffix="%")
    return _axes(fig)


def equity(curves: dict) -> go.Figure:
    fig = go.Figure()
    for (name, s), color in zip(curves.items(), [BLUE, ORANGE, GREY]):
        fig.add_trace(go.Scatter(x=s.index, y=s, name=name, line=dict(color=color, width=2),
                                 hovertemplate="%{y:,.0f}"))
    fig.update_layout(**LAYOUT, title="Portfolio value, starting with 10,000",
                      yaxis_tickformat=",.0f")
    return _axes(fig)


def histogram(trades: pd.DataFrame) -> go.Figure:
    fig = go.Figure(go.Histogram(x=trades["net"] * 100, nbinsx=40, marker=dict(
        color=BLUE, line=dict(color="white", width=2)), hovertemplate="%{x}%: %{y} trades<extra></extra>"))
    fig.add_vline(x=0, line=dict(color=GREY, dash="dot"))
    fig.update_layout(**{**LAYOUT, "hovermode": "closest"},
                      title="Every trade's result after costs", xaxis_ticksuffix="%",
                      yaxis_title="Number of trades", bargap=0.05)
    return _axes(fig)


def by_ticker(trades: pd.DataFrame) -> go.Figure:
    g = trades.groupby("ticker")["net"].agg(["mean", "count"]).sort_values("mean")
    fig = go.Figure(go.Bar(
        y=g.index, x=g["mean"] * 100, orientation="h",
        marker=dict(color=[BLUE if v >= 0 else ORANGE for v in g["mean"]]),
        text=[f"{m*100:+.1f}%  (n={n})" for m, n in zip(g["mean"], g["count"])],
        textposition="outside", textfont=dict(color=TEXT2),
        hovertemplate="%{y}: %{x:.1f}% average<extra></extra>"))
    fig.update_layout(**{**LAYOUT, "hovermode": "closest", "height": max(420, 26 * len(g) + 120)},
                      title="Average trade result by stock (blue = gain, orange = loss)",
                      xaxis_ticksuffix="%", showlegend=False)
    return _axes(fig)


def ticker_chart(ticker: str, df: pd.DataFrame, trades: pd.DataFrame, attn_z: float) -> go.Figure:
    t = trades[trades["ticker"] == ticker]
    fig = make_subplots(rows=2, cols=1, shared_xaxes=True, row_heights=[0.65, 0.35],
                        vertical_spacing=0.06,
                        subplot_titles=(f"{ticker} price (log scale)", "Attention vs normal (z-score)"))
    fig.add_trace(go.Scatter(x=df.index, y=df["Close"], name="Price", line=dict(color=TEXT2, width=1.5),
                             hovertemplate="%{y:.2f}"), 1, 1)
    fig.add_trace(go.Scatter(x=t["entry_date"], y=t["entry"], mode="markers", name="Buy",
                             marker=dict(color=BLUE, size=9, line=dict(color="white", width=2)),
                             hovertemplate="Buy %{y:.2f}"), 1, 1)
    ex = df["Close"].reindex(t["exit_date"])
    fig.add_trace(go.Scatter(x=t["exit_date"], y=ex.values, mode="markers", name="Fully sold",
                             marker=dict(color=ORANGE, size=9, symbol="diamond", line=dict(color="white", width=2)),
                             text=[f"{r*100:+.1f}%" for r in t["net"]],
                             hovertemplate="Sold, trade %{text}"), 1, 1)
    fig.add_trace(go.Scatter(x=df.index, y=df["attn_z"], name="Attention z", line=dict(color=BLUE, width=1.5),
                             hovertemplate="%{y:.1f}", showlegend=False), 2, 1)
    fig.add_hline(y=attn_z, line=dict(color=GREY, dash="dot"), row=2, col=1)
    fig.update_yaxes(type="log", row=1, col=1)
    fig.update_layout(**{**LAYOUT, "height": 560})
    return _axes(fig)


def _table(df: pd.DataFrame) -> str:
    return df.to_html(index=False, classes="tbl", border=0, escape=True)


def build(path, kpis: list, figures: list, comparison: pd.DataFrame, trades: pd.DataFrame, notes: str):
    parts, first = [], True
    for title, fig in figures:
        parts.append(f"<section><h2>{html.escape(title)}</h2>"
                     + fig.to_html(full_html=False, include_plotlyjs="inline" if first else False,
                                   config={"displaylogo": False}) + "</section>")
        first = False
    tiles = "".join(f"<div class='tile'><div class='v'>{html.escape(v)}</div>"
                    f"<div class='k'>{html.escape(k)}</div></div>" for k, v in kpis)
    recent = trades.sort_values("entry_date", ascending=False).head(40).copy()
    for c in ("signal", "entry_date", "exit_date"):
        recent[c] = recent[c].dt.strftime("%Y-%m-%d")
    recent["entry"] = recent["entry"].map("{:.2f}".format)
    for c in ("gross", "net"):
        recent[c] = (recent[c] * 100).map("{:+.1f}%".format)
    page = f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<title>Hype Tracker</title><style>
body{{font-family:-apple-system,Segoe UI,Helvetica,Arial;color:{TEXT};max-width:1150px;margin:32px auto;padding:0 20px;background:#fff}}
h1{{margin-bottom:4px}} .sub{{color:{TEXT2};margin-top:0}}
h2{{font-size:18px;margin:36px 0 6px}}
.tiles{{display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:12px;margin:20px 0}}
.tile{{border:1px solid #e6e6e6;border-radius:10px;padding:14px 16px}}
.tile .v{{font-size:24px;font-weight:600}} .tile .k{{color:{TEXT2};font-size:13px;margin-top:4px}}
.tbl{{border-collapse:collapse;font-size:13px;width:100%}}
.tbl th,.tbl td{{padding:6px 10px;border-bottom:1px solid #eee;text-align:right}}
.tbl th{{color:{TEXT2};font-weight:600}} .tbl td:first-child,.tbl th:first-child{{text-align:left}}
.notes{{color:{TEXT2};font-size:14px;line-height:1.55}}
</style></head><body>
<h1>Hype Tracker</h1>
<p class="sub">Can you profit from social-media hype spikes before they fade? A backtest on real data.</p>
<div class="tiles">{tiles}</div>
{''.join(parts)}
<section><h2>Strategy comparison</h2>{_table(comparison)}</section>
<section><h2>Most recent 40 trades</h2>{_table(recent)}</section>
<section><h2>How it works and limits</h2><div class="notes">{notes}</div></section>
</body></html>"""
    path.write_text(page, encoding="utf-8")
