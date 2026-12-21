import streamlit as st
import pandas as pd
import plotly.express as px
from supabase import create_client

st.set_page_config(page_title="BIST Panel", page_icon="📈", layout="wide")

# --- Bağlantı ---
@st.cache_resource
def get_supabase():
    return create_client(st.secrets["SUPABASE_URL"], st.secrets["SUPABASE_ANON"])

supabase = get_supabase()

st.title("📈 BIST Panel")
st.caption("Supabase • Canlı veri • Yatırım tavsiyesi değildir")

# --- En son tarihi bul ---
@st.cache_data(ttl=300)
def get_last_date():
    res = supabase.table("bist_scores").select("trade_date").order("trade_date", desc=True).limit(1).execute()
    if res.data:
        return res.data[0]["trade_date"]
    return None

last_date = get_last_date()

# --- Sidebar ---
st.sidebar.header("Filtreler")
selected_date = st.sidebar.date_input("Tarih", value=pd.to_datetime(last_date) if last_date else None)
min_score = st.sidebar.slider("Min Skor", 0, 100, 50)
search_ticker = st.sidebar.text_input("Ticker Ara", "").upper().strip()

tab1, tab2, tab3 = st.tabs(["🏆 Skorlar", "📊 Hisse Detay", "🔥 Bugün"])

# ============ TAB 1: SKORLAR ============
with tab1:
    st.subheader(f"Skorlar • {selected_date}")
    
    q = supabase.table("bist_scores").select("*").eq("trade_date", str(selected_date)).order("score", desc=True).limit(200).execute()
    df = pd.DataFrame(q.data)

    if df.empty:
        st.warning("Bu tarihte skor yok. Önce BIST Score workflow'unu çalıştır.")
    else:
        # Üst metrikler
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Toplam Hisse", len(df))
        c2.metric("Ort. Skor", round(df["score"].mean(), 1))
        c3.metric("Skor >= 70", len(df[df["score"] >= 70]))
        c4.metric("En Yüksek", f"{df.iloc[0]['ticker']} - {df.iloc[0]['score']:.1f}")

        # Filtre
        df_show = df[df["score"] >= min_score]
        if search_ticker:
            df_show = df_show[df_show["ticker"] == search_ticker]

        st.dataframe(
            df_show,
            use_container_width=True,
            hide_index=True,
            column_config={
                "score": st.column_config.ProgressColumn("Skor", min_value=0, max_value=100, format="%.1f"),
                "ret_1m": st.column_config.NumberColumn("1A Getiri %", format="%.2f"),
                "ret_3m": st.column_config.NumberColumn("3A Getiri %", format="%.2f"),
                "rsi_14": st.column_config.NumberColumn("RSI", format="%.1f"),
            }
        )

        # Top 20 grafik
        top20 = df.head(20).sort_values("score")
        fig = px.bar(top20, x="score", y="ticker", orientation="h", title="Top 20 Skor", color="score", color_continuous_scale="Greens")
        st.plotly_chart(fig, use_container_width=True)

# ============ TAB 2: HİSSE DETAY ============
with tab2:
    ticker = st.text_input("Ticker", value=search_ticker or "THYAO").upper().strip()
    if ticker:
        # Son 90 gün fiyat
        res = supabase.table("bist_daily").select("*").eq("ticker", ticker).order("trade_date", desc=True).limit(90).execute()
        df_price = pd.DataFrame(res.data).sort_values("trade_date")

        # Skor geçmişi
        res2 = supabase.table("bist_scores").select("*").eq("ticker", ticker).order("trade_date", desc=True).limit(30).execute()
        df_score = pd.DataFrame(res2.data).sort_values("trade_date")

        if df_price.empty:
            st.warning(f"{ticker} için fiyat verisi yok")
        else:
            last = df_price.iloc[-1]
            prev = df_price.iloc[-2] if len(df_price) > 1 else last
            change = (last["closing_price"] - prev["closing_price"]) / prev["closing_price"] * 100 if prev["closing_price"] else 0

            c1, c2, c3, c4 = st.columns(4)
            c1.metric("Son Fiyat", f"{last['closing_price']:.2f} ₺", f"%{change:.2f}")
            c2.metric("Son Tarih", str(last["trade_date"]))
            if not df_score.empty:
                c3.metric("Skor", f"{df_score.iloc[-1]['score']:.1f}")
                c4.metric("RSI", f"{df_score.iloc[-1].get('rsi_14', 0):.1f}")

            fig = px.line(df_price, x="trade_date", y="closing_price", title=f"{ticker} - Kapanış Fiyatı")
            st.plotly_chart(fig, use_container_width=True)

            if not df_score.empty:
                fig2 = px.line(df_score, x="trade_date", y="score", title=f"{ticker} - Skor Geçmişi", markers=True)
                st.plotly_chart(fig2, use_container_width=True)

            st.dataframe(df_price.tail(30).sort_values("trade_date", ascending=False), use_container_width=True, hide_index=True)

# ============ TAB 3: BUGÜN ============
with tab3:
    st.subheader(f"Bugün • {selected_date}")
    # Günlük veriden bugünün değişimini hesapla - basit versiyon: bist_daily'den son 2 gün
    q = supabase.table("bist_daily").select("*").eq("trade_date", str(selected_date)).order("closing_price", desc=True).limit(100).execute()
    df_today = pd.DataFrame(q.data)
    if df_today.empty:
        st.info("Bugün için bist_daily verisi yok. BIST Daily workflow'unun çalıştığını kontrol et.")
    else:
        st.dataframe(df_today, use_container_width=True, hide_index=True)
        st.caption(f"{len(df_today)} hisse listelendi. Yükselen/düşen % için skor tablosundaki ret_1d alanını kullanacağız, onu ekleyelim istersen.")
