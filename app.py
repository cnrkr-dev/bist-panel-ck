import streamlit as st
import pandas as pd
import numpy as np
import plotly.graph_objects as go
from supabase import create_client

st.set_page_config(page_title="BIST Pro Panel", page_icon="📈", layout="wide")

# ---------- MODERN CSS ----------
st.markdown("""
<style>
    .main { background-color: #0E1117; }
    .metric-card {
        background: linear-gradient(135deg, #1E293B 0%, #0F172A 100%);
        border: 1px solid #334155;
        border-radius: 16px;
        padding: 18px;
        text-align: center;
    }
    .metric-card h3 { color: #94A3B8; font-size: 12px; margin: 0; text-transform: uppercase; letter-spacing: 1px; }
    .metric-card h2 { color: white; font-size: 26px; margin: 6px 0 0 0; }
    .metric-card p { font-size: 13px; margin: 4px 0 0 0; }
    .up { color: #4ADE80; } .down { color: #F87171; } .neutral { color: #FBBF24; }
    .badge-al { background: #16A34A; color: white; padding: 6px 14px; border-radius: 20px; font-weight: bold; }
    .badge-sat { background: #DC2626; color: white; padding: 6px 14px; border-radius: 20px; font-weight: bold; }
    .badge-notr { background: #D97706; color: white; padding: 6px 14px; border-radius: 20px; font-weight: bold; }
    .sr-box { background: #1E293B; border-left: 4px solid #3B82F6; border-radius: 10px; padding: 12px 16px; margin: 6px 0; }
    .sr-res { border-left-color: #EF4444; }
    .sr-sup { border-left-color: #22C55E; }
    .sr-cur { border-left-color: #F59E0B; }
</style>
""", unsafe_allow_html=True)

if "SUPABASE_URL" not in st.secrets:
    st.error("Secrets eksik! Manage app > Settings > Secrets")
    st.stop()

@st.cache_resource
def get_supabase():
    return create_client(st.secrets["SUPABASE_URL"], st.secrets["SUPABASE_ANON"])
supabase = get_supabase()

# ---------- YARDIMCI FONKSİYONLAR ----------
def calc_support_resistance(df):
    """Son 90 gün verisinden destek/direnç hesapla"""
    if len(df) < 20:
        return [], [], None, None
    closes = df["closing_price"].values
    highs = df["high_price"].values if "high_price" in df else closes
    lows = df["low_price"].values if "low_price" in df else closes

    last = closes[-1]
    period_high = np.max(highs)
    period_low = np.min(lows)

    # Fibonacci - son 90 gün tepe-dip
    diff = period_high - period_low
    fib_levels = [
        ("Fib 0.786", period_low + diff * 0.786),
        ("Fib 0.618", period_low + diff * 0.618),
        ("Fib 0.5", period_low + diff * 0.5),
        ("Fib 0.382", period_low + diff * 0.382),
        ("Fib 0.236", period_low + diff * 0.236),
    ]

    # Son 20 günün yerel dip/tepe
    recent = df.tail(20)
    # Psikolojik seviyeler - en yakın yuvarlak sayılar
    psych = []
    for mult in [1, 5, 10]:
        base = round(last / mult) * mult
        psych.extend([base - mult, base, base + mult])

    all_levels = []
    for name, val in fib_levels:
        all_levels.append((name, val))
    for v in psych:
        all_levels.append((f"Psikolojik {v:.0f}", float(v)))
    all_levels.append(("90G Zirve", float(period_high)))
    all_levels.append(("90G Dip", float(period_low)))

    # MA'lar da destek/direnç olabilir
    if len(closes) >= 20:
        all_levels.append(("MA20", float(np.mean(closes[-20:]))))
    if len(closes) >= 50:
        all_levels.append(("MA50", float(np.mean(closes[-50:]))))

    supports = sorted([(n, v) for n, v in all_levels if v < last * 0.995], key=lambda x: -x[1])[:4]
    resistances = sorted([(n, v) for n, v in all_levels if v > last * 1.005], key=lambda x: x[1])[:4]
    return supports, resistances, period_high, period_low

def get_signal(score, rsi, price, ma20):
    if score >= 75 and rsi < 70:
        return "GÜÇLÜ AL", "badge-al"
    if score >= 60:
        return "AL", "badge-al"
    if score <= 30:
        return "SAT", "badge-sat"
    if rsi and rsi >= 70:
        return "AŞIRI ALIM - DİKKAT", "badge-notr"
    return "NÖTR", "badge-notr"

# ---------- HEADER ----------
st.title("📈 BIST Pro Panel")
st.caption("Canlı Supabase verisi • Destek / Direnç + Teknik Analiz • Yatırım tavsiyesi değildir")

@st.cache_data(ttl=300)
def get_last_date():
    res = supabase.table("bist_scores").select("trade_date").order("trade_date", desc=True).limit(1).execute()
    return res.data[0]["trade_date"] if res.data else None

last_date = get_last_date()
selected_date = st.sidebar.date_input("Tarih", value=pd.to_datetime(last_date) if last_date else None)
min_score = st.sidebar.slider("Min Skor", 0, 100, 50)
ticker_input = st.sidebar.text_input("Hisse Ara", "THYAO").upper().strip()

tab1, tab2, tab3 = st.tabs(["🏆 Skorlar", "📊 Hisse Analiz", "🔥 Piyasa Özeti"])

# ================= TAB 1 =================
with tab1:
    q = supabase.table("bist_scores").select("*").eq("trade_date", str(selected_date)).order("score", desc=True).limit(300).execute()
    df = pd.DataFrame(q.data)
    if df.empty:
        st.warning("Bu tarihte skor yok")
    else:
        c1, c2, c3, c4 = st.columns(4)
        with c1: st.markdown(f"<div class='metric-card'><h3>Toplam Hisse</h3><h2>{len(df)}</h2></div>", unsafe_allow_html=True)
        with c2: st.markdown(f"<div class='metric-card'><h3>Ort. Skor</h3><h2>{df['score'].mean():.1f}</h2></div>", unsafe_allow_html=True)
        with c3: st.markdown(f"<div class='metric-card'><h3>Skor ≥ 70</h3><h2 style='color:#4ADE80'>{len(df[df['score']>=70])}</h2></div>", unsafe_allow_html=True)
        with c4: st.markdown(f"<div class='metric-card'><h3>En Yüksek</h3><h2>{df.iloc[0]['ticker']}</h2><p>{df.iloc[0]['score']:.1f} puan</p></div>", unsafe_allow_html=True)

        st.markdown("---")
        df_show = df[df["score"] >= min_score].copy()
        if ticker_input:
            df_show = df_show[df_show["ticker"] == ticker_input]

        # Sinyal sütunu ekle
        def sig_row(r):
            s, _ = get_signal(r.get("score", 0), r.get("rsi_14"), None, None)
            return s
        df_show["Sinyal"] = df_show.apply(sig_row, axis=1)

        st.dataframe(
            df_show[["ticker", "score", "Sinyal", "ret_1m", "ret_3m", "rsi_14"]],
            use_container_width=True, hide_index=True,
            column_config={
                "score": st.column_config.ProgressColumn("Skor", min_value=0, max_value=100, format="%.1f"),
                "ret_1m": st.column_config.NumberColumn("1A %", format="%.2f"),
                "ret_3m": st.column_config.NumberColumn("3A %", format="%.2f"),
                "rsi_14": st.column_config.NumberColumn("RSI", format="%.1f"),
            }
        )

# ================= TAB 2: HİSSE ANALİZ =================
with tab2:
    ticker = st.text_input("Ticker", value=ticker_input or "THYAO", key="detail_ticker").upper().strip()
    if ticker:
        res = supabase.table("bist_daily").select("*").eq("ticker", ticker).order("trade_date", desc=True).limit(120).execute()
        df_price = pd.DataFrame(res.data).sort_values("trade_date")
        res2 = supabase.table("bist_scores").select("*").eq("ticker", ticker).order("trade_date", desc=True).limit(1).execute()
        score_row = res2.data[0] if res2.data else {}

        if df_price.empty:
            st.warning(f"{ticker} için veri yok")
        else:
            last = df_price.iloc[-1]
            prev = df_price.iloc[-2] if len(df_price) > 1 else last
            price = float(last["closing_price"])
            change = (price - float(prev["closing_price"])) / float(prev["closing_price"]) * 100 if float(prev["closing_price"]) else 0
            rsi = float(score_row.get("rsi_14", 0) or 0)
            score = float(score_row.get("score", 0) or 0)
            closes = df_price["closing_price"].values
            ma20 = float(np.mean(closes[-20:])) if len(closes) >= 20 else price
            ma50 = float(np.mean(closes[-50:])) if len(closes) >= 50 else price
            vol = float(last.get("total_traded_volume", 0) or 0)

            signal, badge = get_signal(score, rsi, price, ma20)

            # Üst kartlar
            c1, c2, c3, c4 = st.columns(4)
            cls = "up" if change >= 0 else "down"
            with c1: st.markdown(f"<div class='metric-card'><h3>{ticker} • Son Fiyat</h3><h2>{price:.2f} ₺</h2><p class='{cls}'>%{change:+.2f} (1 gün)</p></div>", unsafe_allow_html=True)
            with c2: st.markdown(f"<div class='metric-card'><h3>Skor</h3><h2>{score:.1f}</h2><p><span class='{badge}'>{signal}</span></p></div>", unsafe_allow_html=True)
            with c3: st.markdown(f"<div class='metric-card'><h3>RSI (14)</h3><h2>{rsi:.1f}</h2><p>{'Aşırı Alım' if rsi>=70 else 'Aşırı Satım' if rsi<=30 else 'Normal Bölge'}</p></div>", unsafe_allow_html=True)
            with c4: st.markdown(f"<div class='metric-card'><h3>Hacim</h3><h2>{vol:,.0f}</h2><p>Adet</p></div>", unsafe_allow_html=True)

            st.markdown("---")

            # Grafik + Destek/Direnç yan yana
            col_g, col_sr = st.columns([2, 1])
            with col_g:
                fig = go.Figure()
                fig.add_trace(go.Scatter(x=df_price["trade_date"], y=df_price["closing_price"], mode="lines", name="Fiyat", line=dict(color="#3B82F6", width=2)))
                if len(closes) >= 20:
                    fig.add_trace(go.Scatter(x=df_price["trade_date"], y=pd.Series(closes).rolling(20).mean(), mode="lines", name="MA20", line=dict(color="#F59E0B", dash="dash")))
                if len(closes) >= 50:
                    fig.add_trace(go.Scatter(x=df_price["trade_date"], y=pd.Series(closes).rolling(50).mean(), mode="lines", name="MA50", line=dict(color="#22C55E", dash="dot")))
                fig.update_layout(title=f"{ticker} - Fiyat + MA20/MA50", template="plotly_dark", height=380, margin=dict(l=10, r=10, t=40, b=10))
                st.plotly_chart(fig, use_container_width=True)

                # MA tablosu
                st.markdown(f"""
                **Teknik Özet:**
                - MA20: **{ma20:.2f} ₺** → Fiyat {'üstünde ✅' if price > ma20 else 'altında ❌'}
                - MA50: **{ma50:.2f} ₺** → Fiyat {'üstünde ✅' if price > ma50 else 'altında ❌'}
                - Son 90G Zirve/Dip aşağıda destek/dirençte hesaplanıyor
                """)

            with col_sr:
                st.subheader("🎯 Destek / Direnç")
                supports, resistances, ph, pl = calc_support_resistance(df_price)
                st.markdown(f"<div class='sr-box sr-cur'><b>Şu An:</b> {price:.2f} ₺</div>", unsafe_allow_html=True)
                st.markdown("**🔴 Dirençler**")
                for name, val in resistances:
                    dist = (val - price) / price * 100
                    st.markdown(f"<div class='sr-box sr-res'><b>{val:.2f} ₺</b> <span style='color:#94A3B8'>• {name} • +%{dist:.1f}</span></div>", unsafe_allow_html=True)
                if not resistances:
                    st.info("Üstte yakın direnç yok, zirve tazeleniyor olabilir")
                st.markdown("**🟢 Destekler**")
                for name, val in supports:
                    dist = (price - val) / price * 100
                    st.markdown(f"<div class='sr-box sr-sup'><b>{val:.2f} ₺</b> <span style='color:#94A3B8'>• {name} • -%{dist:.1f}</span></div>", unsafe_allow_html=True)
                if not supports:
                    st.info("Altta yakın destek yok")
                st.caption("Fibonacci (90G tepe-dip) + MA + psikolojik seviyeler birleştirildi. Yatırım tavsiyesi değildir.")

            st.markdown("---")
            st.subheader("📋 Son 30 Gün")
            st.dataframe(df_price.tail(30).sort_values("trade_date", ascending=False), use_container_width=True, hide_index=True)

# ================= TAB 3 =================
with tab3:
    st.subheader(f"Piyasa Özeti • {selected_date}")
    q = supabase.table("bist_scores").select("*").eq("trade_date", str(selected_date)).order("ret_1m", desc=True).limit(100).execute()
    df_m = pd.DataFrame(q.data)
    if not df_m.empty:
        c1, c2 = st.columns(2)
        with c1:
            st.markdown("### 🟢 1 Ayda En Çok Yükselen")
            st.dataframe(df_m.head(10)[["ticker", "score", "ret_1m", "rsi_14"]], use_container_width=True, hide_index=True)
        with c2:
            st.markdown("### 🔴 1 Ayda En Çok Düşen")
            st.dataframe(df_m.tail(10).sort_values("ret_1m")[["ticker", "score", "ret_1m", "rsi_14"]], use_container_width=True, hide_index=True)
    else:
        st.info("Veri yok")
