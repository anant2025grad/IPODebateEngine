import json
from pathlib import Path
import random
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

ROOT = Path(__file__).resolve().parent
st.set_page_config(page_title='ANT | IPO Research Terminal', layout='wide')
st.markdown('''<style>
.stApp {background:#080a0c;color:#e5e7eb;font-family:Consolas,monospace;}
.stApp p,.stApp label,.stApp li {font-family:Consolas,monospace;color:#e5e7eb;line-height:1.5;}
.stApp h1,.stApp h2,.stApp h3,.stApp h4 {font-family:Consolas,monospace;color:#ffb547;}
[data-testid="stMetricValue"] {color:#f1f5f9;font-family:Consolas,monospace;}
[data-testid="stMetricLabel"] p,[data-testid="stCaptionContainer"] p {color:#94a3b8;}
[data-testid="stVerticalBlockBorderWrapper"] {border-radius:0;border-color:#334155;}
.stTabs [data-baseweb="tab-list"] {gap:2px;background:#15232e;flex-wrap:wrap;}
.stTabs [data-baseweb="tab"] {border-radius:0;color:#cbd5e1;font-family:Consolas,monospace;}
.stTabs [aria-selected="true"] {background:#29445a;color:#fff;}
.stApp a {color:#38bdf8;}
.block-container {padding-top:2rem;max-width:1800px;}
[data-testid="stText"] {white-space:pre-wrap; overflow-wrap:anywhere;}
[data-testid="stText"] pre {white-space:pre-wrap !important; overflow-wrap:anywhere;}
.terminal-strip {background:#15232e;border-left:3px solid #38bdf8;padding:8px 12px;color:#e5e7eb;font-size:13px;}
.pipeline-step {border:1px solid #334155;border-left:3px solid #38bdf8;background:#101923;padding:10px;margin:5px 0;min-height:100px;}
.pipeline-step b {color:#7dd3fc;} .pipeline-step small {color:#a5b4c5;}

/* Presentation-only transitions; preserve the existing terminal palette. */
[data-testid="stSegmentedControl"] button {
    border-radius:999px !important;
    transition:background-color 180ms ease, border-color 180ms ease, color 180ms ease, transform 180ms ease;
}
[data-testid="stSegmentedControl"] button:hover {transform:translateY(-1px);}
[data-testid="stSegmentedControl"] button[aria-pressed="true"] {
    background:#29445a !important;color:#e5e7eb !important;border-color:#38bdf8 !important;
}
@keyframes terminal-reveal {from {opacity:.15;} to {opacity:1;}}
@keyframes terminal-shimmer {0% {background-position:200% 0;opacity:1;} 70% {opacity:.65;} 100% {background-position:-100% 0;opacity:0;}}
.st-key-terminal_content [data-testid="stElementContainer"],
.st-key-market_content [data-testid="stPlotlyChart"] {animation:terminal-reveal 420ms ease-out both;}
.st-key-terminal_content [data-testid="stElementContainer"]:has([data-testid="stMarkdownContainer"], [data-testid="stDataFrame"], [data-testid="stPlotlyChart"], [data-testid="stMetricValue"]),
.st-key-market_content [data-testid="stPlotlyChart"] {position:relative;}
.st-key-terminal_content [data-testid="stElementContainer"]:has([data-testid="stMarkdownContainer"], [data-testid="stDataFrame"], [data-testid="stPlotlyChart"], [data-testid="stMetricValue"])::after,
.st-key-market_content [data-testid="stPlotlyChart"]::after {
    content:"";position:absolute;inset:0;pointer-events:none;
    background:linear-gradient(100deg,#15232e 15%,#29445a 48%,#15232e 80%);
    background-size:220% 100%;animation:terminal-shimmer 420ms ease-out both;
}
@media (prefers-reduced-motion:reduce) {
    [data-testid="stSegmentedControl"] button {transition:none;transform:none!important;}
    .st-key-terminal_content [data-testid="stElementContainer"], .st-key-market_content [data-testid="stPlotlyChart"] {animation:none!important;}
    .st-key-terminal_content [data-testid="stElementContainer"]::after, .st-key-market_content [data-testid="stPlotlyChart"]::after {display:none!important;}
}
</style>''',unsafe_allow_html=True)

def load(name):
    try:
        return json.loads((ROOT/name).read_text(encoding='utf-8'))
    except (OSError, ValueError) as exc:
        st.error(f'{name}: {exc}')
        st.stop()

results=load('debate_results.json')
context=load('debate_evidence.json')
registry=context['evidence']['evidence_registry']
meta=results.get('metadata',{})
if meta.get('evidence_hash') != context.get('metadata',{}).get('evidence_hash'):
    st.error('Results and evidence snapshot hashes differ. Load matching files.')
    st.stop()
history=results.get('history',[])
judge=(results.get('judge') or {}).get('response',{})
weights={'evidence_quality':.30,'financial_accuracy':.25,'logical_reasoning':.20,'valuation_justification':.15,'counterargument_effectiveness':.10}
claims=[c for t in history for c in t.get('financial_validation',{}).get('claims',[])]
verified=sum(c.get('status')=='verified' for c in claims)
failed=sum(c.get('status')=='failed' for c in claims)

def readable_label(value):
    if not isinstance(value, str):
        return value
    if '_' not in value and not value.islower():
        return value
    acronyms = {'ev':'EV', 'ebitda':'EBITDA', 'fcf':'FCF', 'eps':'EPS', 'ttm':'TTM', 'yoy':'YoY', 'cagr':'CAGR', 'usd':'USD', 'pct':'%', 'api':'API', 'id':'ID', 'ocf':'OCF'}
    return ' '.join(acronyms.get(word.lower(), word.capitalize()) for word in value.replace('_',' ').split())

def display_table(frame, **kwargs):
    # Rename presentation labels only; leave source data and evidence IDs intact.
    frame = frame.copy()
    frame.columns = [readable_label(c) for c in frame.columns]
    frame.index = frame.index.map(readable_label)
    if frame.index.name:
        frame.index.name = readable_label(frame.index.name)
    return st.dataframe(frame, **kwargs)

def score(side):
    scores=judge.get(side+'_scores',{})
    return sum(scores[k]*w for k,w in weights.items()) if all(k in scores for k in weights) else None

def fmt(v): return f'{v:.2f}' if v is not None else 'N/A'

def chart(fig,height=260):
    fig.update_layout(template='plotly_dark',paper_bgcolor='#080a0c',plot_bgcolor='#15232e',font=dict(family='Consolas, monospace',color='#cbd5e1'),height=height,margin=dict(l=12,r=12,t=20,b=20),legend=dict(orientation='h'))
    fig.update_xaxes(gridcolor='#334155');fig.update_yaxes(gridcolor='#334155')
    st.plotly_chart(fig,use_container_width=True)

st.markdown('### ANT US  /  IPO RESEARCH TERMINAL')
st.caption('ANTHROPIC, PBC  |  SIMULATED CASE STUDY  |  NOT LIVE MARKET DATA')
st.markdown('<div class="terminal-strip">RESEARCH / FINANCIAL ANALYSIS / MULTI-AGENT DEBATE</div>',unsafe_allow_html=True)
main,side=st.columns([3,1],gap='small')
with side:
    with st.container(border=True):
        st.markdown('#### ANT US EQUITY')
        st.caption('SYNTHETIC PRICE SERIES • NO LIVE QUOTES')
        rng=random.Random(42)
        rows=[]; price=83.0
        for day in range(1,61):
            op=price; close=round(op*(1+rng.gauss(.001,.025)),2)
            high=round(max(op,close)*(1+rng.uniform(0,.015)),2)
            low=round(min(op,close)*(1-rng.uniform(0,.015)),2)
            rows.append((day,op,high,low,close));price=close
        df=pd.DataFrame(rows,columns=['Session','Open','High','Low','Close'])
        st.metric('SIMULATED LAST',f'${price:.2f}',f'{(price/83-1)*100:+.2f}% vs offer')
        view=st.segmented_control('PRICE VIEW',['Area','Candles'],default='Area',selection_mode='single',label_visibility='collapsed',key='price_view') or 'Area'
        fig=go.Figure(go.Candlestick(x=df.Session,open=df.Open,high=df.High,low=df.Low,close=df.Close,increasing_line_color='#32c778',decreasing_line_color='#e64b4b'))
        if view=='Area':
            fig=go.Figure(go.Scatter(x=df.Session,y=df.Close,mode='lines',line=dict(color='#7dd3fc',width=1.5),fill='tozeroy',fillcolor='rgba(14,116,190,0.35)'))
            fig.update_yaxes(range=[min(83,df.Low.min())*.98,max(83,df.High.max())*1.02])
        fig.add_hline(y=83,line_dash='dot',line_color='#ffb34d');fig.update_layout(xaxis_rangeslider_visible=False)
        with st.container(key='market_content'):
            chart(fig,250)
        st.caption('60 synthetic sessions • fixed seed • $83 case-study offer • unrelated to debate verdict')
    with st.container(border=True):
        st.markdown('#### SYSTEM STATUS')
        st.write(str(meta.get('status','unknown')).upper())
        st.write(f'Agent turns: {len(history)}/6')
        st.write(f'Evidence entries: {len(registry)}')
        st.write(f'Elapsed: {meta.get("elapsed_seconds","N/A")} s')
        st.write(f'Reported tokens: {results.get("usage",{}).get("total_tokens",0):,}')
with main:
    pages = ['01) OVERVIEW', '02) FINANCIALS', '03) DEBATE', '04) EVIDENCE', '05) JUDGE', '06) SYSTEM', '07) AI / RAG']
    page = st.segmented_control("TERMINAL FUNCTION", pages, default=pages[0], selection_mode="single", label_visibility="collapsed", key="terminal_page") or pages[0]
    with st.container(key='terminal_content'):
        try:
            if page == pages[0]:
                a,b,c=st.columns(3);a.metric('BULL SCORE',fmt(score('bull')));b.metric('BEAR SCORE',fmt(score('bear')));c.metric('VERIFIED',f'{verified}/{len(claims)}')
                st.markdown('#### INVESTMENT THESIS')
                for agent in ('bull','bear'):
                    turns=[t for t in history if t.get('agent')==agent]
                    if turns:
                        st.markdown("**" + agent.upper() + " CASE**")
                        st.text(str(turns[-1].get("response", {}).get("thesis") or "Thesis unavailable."))
                st.markdown('#### JUDGE CONCLUSION')
                st.text(str(judge.get("conclusion") or "Pending"))
            elif page == pages[1]:
                statements=[e for e in registry.values() if e.get('type')=='financial_statement']
                names=sorted({e['statement'] for e in statements})
                if names:
                    name=st.selectbox('STATEMENT',names,format_func=readable_label)
                    data=pd.DataFrame([e for e in statements if e['statement']==name])
                    st.caption('Source units: USD millions unless share or per-share metric. Period lengths may differ.')
                    display_table(data.pivot_table(index='metric',columns='period',values='value',aggfunc='first',sort=False),use_container_width=True)
                    metric=st.selectbox('CHART METRIC',data.metric.unique(),format_func=readable_label)
                    series=data[data.metric==metric];chart(go.Figure(go.Bar(x=series.period,y=series.value,marker_color='#38bdf8')))
                st.markdown('#### COMPARABLE COMPANY METRICS')
                comps=[e for e in registry.values() if e.get('type')=='comparable_company']
                if comps: display_table(pd.DataFrame(comps).pivot_table(index='metric',columns='ticker',values='value',aggfunc='first'),use_container_width=True)
            elif page == pages[2]:
                for turn in history:
                    response=turn.get('response',{})
                    with st.expander(f"ROUND {turn.get('round')} / {turn.get('agent','').upper()}"):
                        st.write(response.get('thesis',''))
                        for arg in response.get('arguments',[]):
                            st.markdown('**'+arg.get('title','')+'**');st.write(arg.get('reasoning',''));st.markdown(':blue['+' | '.join(arg.get('evidence_ids',[]))+']')
                        st.json(response.get('valuation_assumptions',{}),expanded=False)
                        for field in ('counterarguments','risks','falsification_criteria'):
                            st.markdown('**'+field.replace('_',' ').upper()+'**')
                            for item in response.get(field,[]): st.write(item)
                        st.json(turn.get('financial_validation',{}),expanded=False)
            elif page == pages[3]:
                query=st.text_input('SEARCH EVIDENCE ID / METRIC / CONTENT').lower()
                ids=[k for k,v in registry.items() if query in (k+' '+json.dumps(v)).lower()]
                st.caption(f'{len(ids)} matching records')
                if ids:
                    key=st.selectbox('EVIDENCE ID',ids);st.json(registry[key])
            elif page == pages[4]:
                if judge:
                    frame=pd.DataFrame({'Bull':judge.get('bull_scores',{}),'Bear':judge.get('bear_scores',{}),'Weight':weights})
                    display_table(frame,use_container_width=True)
                    st.caption('Weighted scores recomputed from category scores; may differ from stored rounding.')
                    for field in ('bull_strengths','bull_weaknesses','bear_strengths','bear_weaknesses','unresolved_questions'):
                        st.markdown('**'+field.replace('_',' ').upper()+'**')
                        for item in judge.get(field,[]): st.write(item)
                    st.write(judge.get('conclusion',''));st.caption(f"Model-reported confidence: {judge.get('confidence','N/A')}")
                else: st.info('Judge evaluation pending.')
            elif page == pages[5]:
                a,b,c=st.columns(3);a.metric('VERIFIED',verified);b.metric('FAILED',failed);c.metric('UNVERIFIABLE',sum(x.get('status')=='unverifiable' for x in claims))
                st.metric('CHECKABLE CLAIM ACCURACY',f'{verified/(verified+failed):.1%}' if verified+failed else 'N/A')
                st.json(results.get('usage',{}));st.json(meta)
            elif page == pages[6]:
                st.markdown('#### AI / RAG — RETRIEVAL INTELLIGENCE')
                st.caption('Keyword-ranked retrieval, not vector search. Offline inspection of the saved evidence snapshot.')
                evidence=context['evidence']
                themes=evidence.get('investment_themes',{})
                narrative={k:v for k,v in registry.items() if v.get('type')=='narrative'}
                structured=len(registry)-len(narrative)
                opening_ids=set()
                for theme in themes.values():
                    ranked=sorted(theme.get('results',[]),key=lambda x:x.get('relevance_score',0),reverse=True)
                    opening_ids.update(x['chunk_id'] for x in ranked[:2] if x.get('chunk_id') in narrative)
                a,b,c=st.columns(3)
                a.metric('STRUCTURED RECORDS',structured)
                b.metric('NARRATIVE RECORDS',len(narrative))
                c.metric('OPENING PASSAGES',len(opening_ids))
                steps=[('01 / INGEST','Local prospectus HTML + comparable company data'),('02 / EXTRACT','Financial tables, narrative sections, derived metrics'),('03 / CHUNK','500 words / 50-word overlap'),('04 / RETRIEVE','Six themes / keyword frequency / top five per theme'),('05 / COMPRESS','All structured records + top two passages per theme + prior citations'),('06 / GENERATE','Gemini bull and bear / three rounds / JSON schemas'),('07 / VALIDATE','Registry values, units, periods and citation IDs'),('08 / JUDGE','Full evidence + debate history + validation / weighted scores')]
                for offset in range(0,len(steps),2):
                    for col,(title,description) in zip(st.columns(2),steps[offset:offset+2]):
                        col.markdown(f'<div class="pipeline-step"><b>{title}</b><br><small>{description}</small></div>',unsafe_allow_html=True)
                st.markdown('#### RETRIEVAL SCORING')
                st.latex(r'S(c)=\sum_{k\in K,\ f(k,c)>0}(1+\ln f(k,c))')
                st.caption('Repeated keyword matches contribute logarithmically. Scores are relevance heuristics, not probabilities.')
                if themes:
                    theme_name=st.selectbox('INVESTMENT THEME',list(themes),format_func=lambda x:x.replace('_',' ').upper())
                    ranked=sorted(themes[theme_name].get('results',[]),key=lambda x:x.get('relevance_score',0),reverse=True)
                    rows=[{'Passage':x['chunk_id'],'Score':x.get('relevance_score',0),'Opening selection':x['chunk_id'] in opening_ids} for x in ranked]
                    if rows:
                        frame=pd.DataFrame(rows)
                        fig=go.Figure(go.Bar(x=frame.Score,y=frame.Passage,orientation='h',marker_color=['#38bdf8' if v else '#475569' for v in frame['Opening selection']]))
                        fig.update_yaxes(autorange='reversed');chart(fig,240)
                        display_table(frame,use_container_width=True,hide_index=True)
                        passage=st.selectbox('INSPECT RETRIEVED PASSAGE',frame.Passage.tolist())
                        entry=registry.get(passage,{})
                        st.caption(f"{entry.get('heading','')} | words {entry.get('start_word','?')}–{entry.get('end_word','?')} | {entry.get('source_file','')}")
                        st.text(entry.get('content','Passage unavailable in registry.'))
                st.markdown('#### PROMPT SCOPE BY TURN')
                prior_citations=set(); scope=[]
                for turn in history:
                    r=turn.get('round'); response=turn.get('response',{})
                    retained=opening_ids | (prior_citations & set(narrative) if r!=1 else set())
                    scope.append({'Turn':f"R{r} {turn.get('agent','').upper()}",'Structured':structured,'Narrative':len(retained),'Input tokens':turn.get('usage',{}).get('prompt_tokens')})
                    for arg in response.get('arguments',[]):
                        prior_citations.update(arg.get('evidence_ids',[]))
                        prior_citations.update(c.get('evidence_id') for c in arg.get('numerical_claims',[]))
                    prior_citations.update(response.get('valuation_assumptions',{}).get('evidence_ids',[]))
                if scope:
                    display_table(pd.DataFrame(scope),use_container_width=True,hide_index=True)
                    st.caption('Scope reconstructed using the current selection algorithm; token counts are recorded API usage. Both opening agents receive independent context.')
                st.markdown('#### VALIDATION / TRACEABILITY')
                st.write(f'{verified} verified / {failed} failed / {len(claims)-verified-failed} other claims')
                st.caption('Verification checks consistency with the registry, not source authenticity or investment outcomes.')
                st.code(str(context.get('metadata',{}).get('evidence_hash','Unavailable')),language=None)
        except Exception as exc:
            st.error(f"{page} failed to render: {type(exc).__name__}: {exc}")
            st.exception(exc)
st.caption('RESEARCH SIMULATION | Evidence consistency is not source authentication or investment advice.')
