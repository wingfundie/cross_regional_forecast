"""Render the report's line, band, scatter and bar exhibits as offline Plotly charts."""
from __future__ import annotations

from matplotlib.collections import FillBetweenPolyCollection, PathCollection
from matplotlib.colors import to_hex
from matplotlib.container import BarContainer
from matplotlib.patches import Polygon, Rectangle
from matplotlib.category import StrCategoryLocator
from matplotlib.ticker import FixedLocator
from plotly.subplots import make_subplots
import plotly.graph_objects as go


def _ticks(axis):
    if isinstance(axis.get_major_locator(), (FixedLocator, StrCategoryLocator)):
        return {"tickvals": list(axis.get_majorticklocs()),
                "ticktext": [label.get_text() for label in axis.get_ticklabels()]}
    return {}


def _hover(x, y, xticks, yticks, ylabel):
    labels = dict(zip(xticks.get("tickvals", []), xticks.get("ticktext", [])))
    categories = dict(zip(yticks.get("tickvals", []), yticks.get("ticktext", [])))
    if categories:
        return dict(customdata=[categories.get(value, str(value)) for value in y],
                    hovertemplate="%{customdata}: %{x:,.2f}<extra>%{fullData.name}</extra>")
    if list(labels.values()) == ["00:30", "06:00", "12:00", "18:00", "24:00"]:
        labels = {period: f"{period//2:02d}:{(period%2)*30:02d}" for period in range(1,49)}
    if labels.get(24) == "00:00":
        labels = {hour: f"{hour%24:02d}:00" for hour in range(4,28)}
    return dict(customdata=[labels.get(value, str(value)) for value in x],
                hovertemplate="%{customdata} · "+ylabel+": %{y:,.2f}<extra>%{fullData.name}</extra>")


def as_plotly(source):
    axes=source.axes
    shared=len(axes)>1 and axes[0].get_shared_x_axes().joined(axes[0],axes[1])
    chart=make_subplots(rows=len(axes), cols=1, shared_xaxes=shared, vertical_spacing=.13)
    named=set()
    marker_labels={}
    for row,ax in enumerate(axes,1):
        xticks,yticks=_ticks(ax.xaxis),_ticks(ax.yaxis)
        hover_ticks=_ticks(axes[-1].xaxis) if shared else xticks
        ylabel=ax.get_ylabel()
        def add(trace, label):
            if label and not label.startswith("_"):
                trace.update(name=label,legendgroup=label,showlegend=label not in named)
                named.add(label)
            else:
                trace.update(showlegend=False)
                if not trace.name:
                    trace.update(name=ylabel.split(" (")[0] or "Comparison")
            chart.add_trace(trace,row=row,col=1)

        for collection in ax.collections:
            color=to_hex(collection.get_facecolors()[0])
            if isinstance(collection, FillBetweenPolyCollection):
                for path in collection.get_paths():
                    x,y=path.vertices.T.tolist()
                    boundary={}
                    for period,value in zip(x,y):
                        boundary.setdefault(period,[]).append(value)
                    periods=sorted(boundary)
                    for label, edge in (("P10",min),("P90",max)):
                        values=[edge(boundary[k]) for k in periods]
                        add(go.Scatter(x=periods,y=values,mode="lines",fill="tonexty" if label=="P90" else None,
                                       fillcolor=color,line=dict(width=0),name=label,
                                       **_hover(periods,values,hover_ticks,yticks,ylabel)),None)
            elif isinstance(collection, PathCollection):
                x,y=collection.get_offsets().T.tolist()
                label=collection.get_label()
                if not label.startswith("_"):
                    marker_labels[color]=label
                add(go.Scatter(x=x,y=y,mode="markers",marker=dict(color=color,size=8),
                               **_hover(x,y,hover_ticks,yticks,ylabel)),marker_labels.get(color))
            else:
                raise ValueError(f"Unsupported report collection {type(collection).__name__}")
        for line in ax.lines:
            x,y=line.get_xdata(orig=False).tolist(),line.get_ydata(orig=False).tolist()
            if line.get_transform() is not ax.transData:
                chart.add_hline(y=y[0],line_width=1,line_color=to_hex(line.get_color()),row=row,col=1)
                continue
            add(go.Scatter(x=x,y=y,mode="lines",line=dict(color=to_hex(line.get_color()),
                           dash="dash" if line.get_linestyle()=="--" else "solid"),
                           **_hover(x,y,hover_ticks,yticks,ylabel)),line.get_label())
        bars=set()
        for container in ax.containers:
            if not isinstance(container,BarContainer):
                raise ValueError("Unsupported report container")
            patches=container.patches
            bars.update(patches)
            horizontal=container.orientation=="horizontal"
            if horizontal:
                x=[p.get_width() for p in patches]
                y=[p.get_y()+p.get_height()/2 for p in patches]
                labels=list(yticks["ticktext"])
                trace=go.Bar(x=x,y=y,orientation="h",width=[p.get_height() for p in patches],customdata=labels,
                             hovertemplate="%{customdata}: %{x:,.0f} AUD/unit<extra>%{fullData.name}</extra>")
            else:
                x=[p.get_x()+p.get_width()/2 for p in patches]
                y=[p.get_height() for p in patches]
                categories=list(xticks["ticktext"])
                trace=go.Bar(x=x,y=y,width=[p.get_width() for p in patches],base=[p.get_y() for p in patches],
                             customdata=categories,hovertemplate="%{customdata} · "+ylabel+": %{y:,.2f}<extra>%{fullData.name}</extra>")
            trace.update(marker_color=to_hex(patches[0].get_facecolor()))
            add(trace,container.get_label())
        for patch in ax.patches:
            if patch in bars:
                continue
            if isinstance(patch,Rectangle):
                lo,hi=patch.get_x(),patch.get_x()+patch.get_width()
            elif isinstance(patch,Polygon):
                lo,hi=patch.get_xy()[:,0].min(),patch.get_xy()[:,0].max()
            else:
                raise ValueError("Unsupported report shading")
            chart.add_vrect(x0=lo,x1=hi,fillcolor=to_hex(patch.get_facecolor()),opacity=patch.get_facecolor()[3],
                            line_width=0,layer="below",row=row,col=1)
        chart.update_xaxes(**xticks,title_text=ax.get_xlabel(),showgrid=False,row=row,col=1)
        chart.update_yaxes(**yticks,title_text=ylabel,gridcolor="#dce4e9",row=row,col=1)
        if row==len(axes) and ax.get_xlabel():
            chart.update_xaxes(title_standoff=9,row=row,col=1)
    chart.update_layout(template=None,plot_bgcolor="white",paper_bgcolor="white",barmode="overlay",
                        dragmode="zoom",hovermode="closest",height=520 if len(axes)>1 else 390,
                        margin=dict(l=12,r=18,t=48,b=16),legend=dict(orientation="h",y=1.01,yanchor="bottom"),
                        font=dict(color="#394952",size=11))
    chart.update_xaxes(automargin=True)
    chart.update_yaxes(automargin=True)
    return chart
