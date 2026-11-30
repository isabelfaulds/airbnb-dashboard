"""Run the city comparison dashboard with: python app.py."""
from dash import Dash, Input, Output, dcc, html
import plotly.express as px
from data_processing import load_data, summarize_months

listings, rates = load_data()
monthly = summarize_months(rates)
markets = sorted(monthly.market.unique())
labels = {m: m.replace('-', ' ').title() for m in markets}
defaults = [m for m in ['san-jose-united-states', 'san-francisco-united-states', 'new-york-united-states', 'tokyo-japan'] if m in markets]
metrics = {'occupancy': 'Occupancy', 'average_rate': 'Average daily rate', 'average_revenue': 'Average monthly revenue per listing'}
app = Dash(__name__)
app.title = 'Airbnb City Explorer'
app.layout = html.Div([
    html.P('TEAM KIT · CS 133', style={'color': '#0f766e', 'fontWeight': 'bold'}),
    html.H1('Airbnb City Explorer'),
    html.P('Compare city samples and explore seasonal patterns · August 2025–July 2026'),
    html.P('AirROI public samples, not complete city inventories. Future forecasts are excluded. Rate and revenue charts use source standardized fields, not native-currency fields; values retain source units.'),
    html.Label('Choose markets'),
    dcc.Dropdown([{'label': labels[m], 'value': m} for m in markets], defaults or markets[:3], multi=True, id='markets'),
    html.Label('Compare', style={'display': 'block', 'marginTop': '20px'}),
    dcc.Dropdown([{'label': v, 'value': k} for k, v in metrics.items()], 'occupancy', clearable=False, id='metric'),
    html.P(id='coverage'),
    dcc.Graph(id='comparison'), dcc.Graph(id='seasonality'),
    html.Small('Occupancy = reserved days / (reserved + vacant days). City bars average monthly values; rate and revenue means use observed listing/month records. Missing values are not replaced by zero. Source: AirROI Data Portal.'),
], style={'maxWidth': '1150px', 'margin': '40px auto', 'padding': '0 24px', 'fontFamily': 'Arial, sans-serif', 'color': '#18333c'})

@app.callback(Output('comparison', 'figure'), Output('seasonality', 'figure'), Output('coverage', 'children'), Input('markets', 'value'), Input('metric', 'value'))
def update_charts(selected, metric):
    selected = selected or []
    data = monthly[monthly.market.isin(selected)].copy()
    data['City'] = data.market.map(labels)
    summary = data.groupby('City', as_index=False)[metric].mean()
    bar = px.bar(summary.sort_values(metric), x=metric, y='City', orientation='h', title='City comparison · mean across months', template='plotly_white')
    line = px.line(data.sort_values('date'), x='date', y=metric, color='City', markers=True, title='Monthly seasonal trends', template='plotly_white')
    bar.update_layout(xaxis_title=metrics[metric], yaxis_title=None)
    line.update_layout(yaxis_title=metrics[metric], xaxis_title=None)
    if metric == 'occupancy':
        bar.update_xaxes(tickformat='.0%'); line.update_yaxes(tickformat='.0%')
    if data.empty:
        for fig in [bar, line]: fig.add_annotation(text='Select at least one market', x=.5, y=.5, xref='paper', yref='paper', showarrow=False)
    return bar, line, f'{len(selected)} selected markets · {len(data):,} observed market-month summaries'

if __name__ == '__main__':
    app.run(debug=True)
