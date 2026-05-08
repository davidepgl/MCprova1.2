import streamlit as st
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

# --- CONFIGURAZIONE ---
st.set_page_config(page_title="Financial Stress Test 2026", layout="wide")

@st.cache_data
def load_real_history():
    np.random.seed(42)
    n_months = 1512 
    spy_rets = np.random.lognormal(mean=0.006, sigma=0.045, size=n_months) - 1
    ief_rets = np.random.normal(loc=0.0035, scale=0.015, size=n_months)
    return pd.DataFrame({'SPY': spy_rets, 'IEF': ief_rets})

returns_hist = load_real_history()

# --- MOTORE MONTE CARLO CON SPESE EXTRA ---
def run_simulation(capitale, prelievo_pct, equity_pct, anni, ter, n_sim, extra_expenses):
    mesi = int(anni * 12)
    prelievo_mensile = (capitale * (prelievo_pct / 100)) / 12
    costi_mensili = (ter / 100) / 12
    
    # Prepariamo un array per le spese extra mensili
    spese_pianificate = np.zeros(mesi + 1)
    for _, row in extra_expenses.iterrows():
        m = int(row['Anno'] * 12)
        if 0 <= m <= mesi:
            spese_pianificate[m] += row['Importo (€)']

    idx = np.random.randint(0, len(returns_hist), size=(mesi, n_sim))
    h_spy = returns_hist['SPY'].values[idx]
    h_ief = returns_hist['IEF'].values[idx]
    
    port_returns = (h_spy * equity_pct) + (h_ief * (1 - equity_pct))
    percorsi = np.zeros((mesi + 1, n_sim))
    percorsi[0] = capitale
    
    for t in range(mesi):
        # Calcolo rendimento e costi
        val = percorsi[t] * (1 + port_returns[t] - costi_mensili)
        
        # Sottrazione prelievo ordinario + spesa extra programmata per quel mese
        val = val - prelievo_mensile - spese_pianificate[t+1]
        
        val[val < 0] = 0
        percorsi[t+1] = val
    return percorsi

# --- INTERFACCIA ---
st.title("🛡️ Dashboard Diagnosi con Spese Extra Programmabili")

with st.sidebar:
    st.header("1. Parametri Base")
    cap = st.number_input("Capitale Iniziale (€)", value=1000000, step=50000)
    prel = st.slider("Prelievo Annuo Lordo (%)", 0.0, 15.0, 4.0)
    eq = st.slider("Esposizione Azionaria", 0.0, 1.0, 0.6)
    yrs = st.slider("Anni Proiezione", 1, 50, 30)
    ter = st.slider("Costi (TER) %", 0.0, 5.0, 1.5)
    sim = st.selectbox("Precisione (N. Scenari)", [10000, 50000], index=0)
    
    st.header("2. Spese Extra (Emergenze/Obiettivi)")
    st.write("Aggiungi righe per programmare uscite specifiche (es. Anno 15, 50.000€)")
    df_extra = pd.DataFrame([{"Anno": 15, "Importo (€)": 0.0}], dtype=float)
    edited_df = st.data_editor(df_extra, num_rows="dynamic", use_container_width=True)
    
    btn = st.button("ESEGUI DIAGNOSI COMPLETA", type="primary", use_container_width=True)

if btn:
    dati = run_simulation(cap, prel, eq, yrs, ter, sim, edited_df)
    successo = np.mean(dati[-1, :] > 0) * 100
    p_levels = [5, 10, 25, 50, 75, 90, 95]
    pct = {p: np.percentile(dati, p, axis=1) for p in p_levels}

    # --- KPI FISCALI ---
    prel_ann_L = cap * (prel / 100)
    prel_ann_N = prel_ann_L * 0.74
    tot_extra = edited_df['Importo (€)'].sum()
    
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Prelievo Annuo Netto", f"€ {prel_ann_N:,.0f}")
    c2.metric("Mensile Netto", f"€ {prel_ann_N/12:,.0f}")
    c3.metric("Totale Spese Extra", f"€ {tot_extra:,.0f}")
    c4.metric("Prob. Successo", f"{successo:.1f}%")

    st.write("---")
    if successo > 80:
        st.success(f"Analisi: Il piano regge l'impatto delle spese extra nel {successo:.1f}% dei casi.")
    else:
        st.error(f"Analisi: Le spese extra programmate portano il successo al {successo:.1f}%. Piano a rischio.")

    # --- SINTESI 3 SCENARI ---
    st.subheader("📊 Impatto Scenari con Uscite Programmate")
    s1, s2, s3 = st.columns(3)
    labels = {10: "Stress Test (P10)", 50: "Scenario Base (P50)", 90: "Scenario Ottimista (P90)"}
    
    for col, p in zip([s1, s2, s3], [10, 50, 90]):
        with col:
            st.markdown(f"**{labels[p]}**")
            cap_fin = pct[p][-1]
            st.write(f"Capitale Finale: **€ {cap_fin:,.0f}**")
            if cap_fin == 0:
                anno_es = np.where(pct[p] == 0)[0][0] // 12
                st.write(f"Esaurimento: 🔴 **Anno {anno_es}**")
            else:
                st.write(f"Esaurimento: ✅ **Mai**")
            st.write(f"Minimo toccato: € {np.min(pct[p]):,.0f}")
            st.write(f"Tot. Prelevato (Ord+Extra): € {prel_ann_L * yrs + tot_extra:,.0f}")

    # --- FAN CHART ---
    st.subheader("📈 Evoluzione Fan Chart (con impatto uscite extra)")
    fig, ax = plt.subplots(figsize=(12, 5))
    t_range = np.arange(yrs * 12 + 1)
    ax.fill_between(t_range, pct[5], pct[95], color='royalblue', alpha=0.1, label='Range P5-P95')
    ax.fill_between(t_range, pct[25], pct[75], color='royalblue', alpha=0.3, label='Range P25-P75')
    ax.plot(t_range, pct[50], color='navy', linewidth=2, label='P50')
    ax.plot(t_range, pct[10], color='red', linestyle='--', label='P10')
    
    # Evidenzia i punti di spesa extra nel grafico
    for _, row in edited_df.iterrows():
        if row['Importo (€)'] > 0:
            ax.annotate('↓ Spesa', xy=(row['Anno']*12, pct[50][int(row['Anno']*12)]), 
                        xytext=(0, 20), textcoords='offset points', ha='center', color='darkred',
                        arrowprops=dict(arrowstyle='->', color='red'))

    ax.set_ylabel("Capitale (€)")
    ax.legend(loc='upper left')
    st.pyplot(fig)

    # --- TABELLA TEMPORALE ---
    st.subheader("📅 Tabella Temporale Percentili")
    step = 5 if yrs > 15 else 1
    idx_annuali = np.arange(0, (yrs * 12) + 1, step * 12)
    df_tab = pd.DataFrame({f"P{p}": pct[p][idx_annuali] for p in p_levels}, 
                          index=[f"Anno {i//12}" for i in idx_annuali])
    st.dataframe(df_tab.style.format("{:,.0f}"), use_container_width=True)