import json
import os
import random
from google import genai
from google.genai import types
import pandas as pd
import streamlit as st

# ---------------------------------------------------------
# 1. ตั้งค่าหน้าเว็บและใส่ชื่อผู้จัดทำ
# ---------------------------------------------------------
st.set_page_config(
    page_title="Japanese Game Vocabulary & JLPT Extractor",
    page_icon="🎮",
    layout="wide",
)

st.title("🎮 ระบบลิสต์คำศัพท์ภาษาญี่ปุ่นจากเกมพร้อมระดับ JLPT")
st.markdown("พัฒนาโดย: **สิริกมล** | ขับเคลื่อนด้วย **Google Gemini API**")
st.divider()

# ---------------------------------------------------------
# 2. เชื่อมต่อ Google Gemini API ผ่าน Streamlit Secrets / Env / Input
# ---------------------------------------------------------
try:
  raw_api_key = st.secrets["GEMINI_API_KEY"]
except (FileNotFoundError, KeyError):
  raw_api_key = os.environ.get("GEMINI_API_KEY", "")

api_key = (raw_api_key or "").strip()

with st.sidebar:
  st.header("⚙️ ตั้งค่าระบบ")
  if api_key:
    st.success("✅ เชื่อมต่อ Gemini API Key เรียบร้อยแล้ว")
  else:
    st.warning("⚠️ ยังไม่พบ GEMINI_API_KEY ในระบบ")
    manual_key = st.text_input(
        "กรอก Gemini API Key ชั่วคราว:", type="password"
    )
    if manual_key:
      api_key = manual_key.strip()

  st.markdown("---")
  st.markdown("**ผู้จัดทำ:** สิริกมล")
  st.markdown("**วิธีใช้งาน:**")
  st.markdown("1. วางบทพูด/คำสั่งจากเกม หรืออัปโหลดไฟล์ CSV/Excel")
  st.markdown("2. เลือกจำนวนคำศัพท์และบริบทของเกม")
  st.markdown("3. กดปุ่มวิเคราะห์ กรองระดับ JLPT และดาวน์โหลด CSV")

# ---------------------------------------------------------
# 3. ตัวอย่างบทพูดตามแนวเกมและรับ Input จาก User
# ---------------------------------------------------------
GENRE_OPTIONS = [
    "ทั่วไป / RPG (ผจญภัย, ไอเทม, ต่อสู้)",
    "Visual Novel / บทสนทนาตัวละคร",
    "Action / ระบบเมนูและคำสั่งเกม",
]

SAMPLE_TEXTS_BY_GENRE = {
    "ทั่วไป / RPG (ผจญภัย, ไอเทม, ต่อสู้)": [
        (
            "冒険者よ、この先の洞窟には強力な魔物が潜んでいる。"
            "回復薬を十分に用意してから挑むがよい。もし全滅したら、最後のセーブポイントからやり直しになるぞ。"
        ),
        (
            "古びた宝箱を開けると、伝説の剣と希少な魔石を手に入れた！"
            "しかし背後から足音が近づいてくる……。"
        ),
        (
            "ボスは残りHPがわずかになると全体攻撃を仕掛けてくる。"
            "防御態勢を整え、状態異常を解除してから総攻撃をかけよう。"
        ),
    ],
    "Visual Novel / บทสนทนาตัวละคร": [
        (
            "「まさかこんなところで再会するなんて思わなかったよ。"
            "……本当に、あれからずっと探してたんだ」"
        ),
        (
            "夕暮れの屋上で、彼女は少し迷ったように俯いた。"
            "「ねえ、もし明日世界が終わるとしたら、どこへ行きたい？」"
        ),
        (
            "「冗談でしょ？そんな約束、本気にしてるわけじゃないよね。"
            "……でも、ちょっとだけ嬉しかったかも」"
        ),
    ],
    "Action / ระบบเมนูและคำสั่งเกม": [
        (
            "【警告】敵の突進攻撃が迫っています！タイミングよく回避ボタンを押してください。"
        ),
        (
            "オートセーブが完了しました。装備を変更して次のステージへ進みますか？"
            "【はい / いいえ】"
        ),
        (
            "コンボ継続中！制限時間内にターゲットを撃破するとボーナススコアを獲得できます。"
        ),
    ],
}

if "genre_focus_select" not in st.session_state:
  st.session_state.genre_focus_select = GENRE_OPTIONS[0]

if "user_text_input" not in st.session_state:
  st.session_state.user_text_input = SAMPLE_TEXTS_BY_GENRE[GENRE_OPTIONS[0]][0]

tab1, tab2 = st.tabs(
    ["✍️ วางบทพูดหรือข้อความจากเกม", "📁 อัปโหลดไฟล์ (CSV / Excel)"]
)

input_texts = []

with tab1:
  col_sample, col_clear = st.columns([3, 1])
  with col_sample:
    if st.button("🎲 สุ่มตัวอย่างบทพูดตามแนวเกมที่เลือก"):
      genre_key = st.session_state.get("genre_focus_select", GENRE_OPTIONS[0])
      pool = SAMPLE_TEXTS_BY_GENRE.get(
          genre_key, SAMPLE_TEXTS_BY_GENRE[GENRE_OPTIONS[0]]
      )
      st.session_state.user_text_input = random.choice(pool)
      st.rerun()
  with col_clear:
    if st.button("🧹 ล้างข้อความ"):
      st.session_state.user_text_input = ""
      st.rerun()

  user_text = st.text_area(
      "ป้อนข้อความหรือบทสนทนาภาษาญี่ปุ่นจากเกม (รองรับหลายบรรทัด):",
      key="user_text_input",
      height=140,
  )
  if user_text.strip():
    input_texts = [
        line.strip() for line in user_text.splitlines() if line.strip()
    ]

with tab2:
  uploaded_file = st.file_uploader(
      "อัปโหลดไฟล์ที่มีข้อความภาษาญี่ปุ่นจากเกม (รองรับ .csv และ .xlsx)",
      type=["csv", "xlsx"],
  )
  if uploaded_file is not None:
    try:
      if uploaded_file.name.endswith(".csv"):
        try:
          df_input = pd.read_csv(uploaded_file, encoding="utf-8-sig")
        except UnicodeDecodeError:
          uploaded_file.seek(0)
          df_input = pd.read_csv(uploaded_file, encoding="cp874")
      else:
        df_input = pd.read_excel(uploaded_file)

      st.write("ตัวอย่างข้อมูลจากไฟล์ที่อัปโหลด:")
      st.dataframe(df_input.head(5), use_container_width=True)

      target_col = st.selectbox(
          "เลือกคอลัมน์ที่เก็บข้อความภาษาญี่ปุ่น:", df_input.columns
      )
      input_texts = df_input[target_col].dropna().astype(str).tolist()
    except Exception as e:
      st.error(f"เกิดข้อผิดพลาดในการอ่านไฟล์: {e}")

col1, col2 = st.columns(2)
with col1:
  num_words = st.slider(
      "จำนวนคำศัพท์ที่ต้องการลิสต์ออกมา:", min_value=3, max_value=20, value=6
  )
with col2:
  genre_focus = st.selectbox(
      "แนวเกม / บริบทที่เน้น:",
      GENRE_OPTIONS,
      key="genre_focus_select",
  )

if len(input_texts) > 15:
  st.info(
      f"ℹ️ พบข้อความทั้งหมด {len(input_texts)} รายการ —"
      " ระบบจะนำ 15 รายการแรกมาวิเคราะห์เพื่อความรวดเร็ว"
  )


# ---------------------------------------------------------
# 4. ฟังก์ชันเรียกใช้ Gemini API (บังคับ Schema และเรียงลำดับ JLPT)
# ---------------------------------------------------------
def extract_game_vocab_with_gemini(
    text_list: list[str], api_key: str, num_words: int, genre: str
) -> list[dict]:
  client = genai.Client(api_key=api_key.strip())
  combined_text = "\n".join(text_list[:15])

  response_schema = {
      "type": "ARRAY",
      "items": {
          "type": "OBJECT",
          "properties": {
              "Japanese_Word": {"type": "STRING"},
              "Reading_Kana": {"type": "STRING"},
              "Part_of_Speech": {"type": "STRING"},
              "Thai_Meaning": {"type": "STRING"},
              "JLPT_Level": {"type": "STRING"},
              "Similar_Words": {"type": "STRING"},
              "Game_Context_Analysis": {"type": "STRING"},
          },
          "required": [
              "Japanese_Word",
              "Reading_Kana",
              "Part_of_Speech",
              "Thai_Meaning",
              "JLPT_Level",
              "Similar_Words",
              "Game_Context_Analysis",
          ],
      },
  }

  prompt = f"""
คุณคือผู้เชี่ยวชาญด้านภาษาศาสตร์ญี่ปุ่น การโลคัลไลเซชัน (Localization) วิดีโอเกมญี่ปุ่น และมาตรฐานระดับความสามารถทางภาษาญี่ปุ่น (JLPT N5-N1)

งานของคุณ:
วิเคราะห์ข้อความจากเกมที่กำหนด แล้วสกัดคำศัพท์ วลี หรือสำนวนภาษาญี่ปุ่นที่มีคุณค่าต่อการเรียนรู้จำนวน {num_words} รายการ โดยให้น้ำหนักกับบริบทแนวเกม: "{genre}"

หลักเกณฑ์การวิเคราะห์ให้แม่นยำและสม่ำเสมอ:
1. การเลือกคำศัพท์: เลือกเฉพาะคำหรือสำนวนที่ปรากฏหรือเกี่ยวข้องโดยตรงกับข้อความ และสะท้อนน้ำเสียง/บริบทของเกม (เช่น คำพูดตัวละคร คำสั่งระบบ ไอเทม สถานที่ หรือสำนวนที่มักเจอในเกม)
2. การแปลความหมาย (Thai_Meaning): แปลเป็นภาษาไทยให้สื่อความหมายตามบริบทในเกมนั้นๆ ก่อน แล้วค่อยวงเล็บความหมายทั่วไปหากความหมายในเกมต่างจากภาษาพูดทั่วไป
3. การระบุระดับ JLPT (JLPT_Level): ประเมินจากระดับความยากของคำศัพท์และคันจิตามเกณฑ์ JLPT โดยให้เลือกใช้เพียงค่าใดค่าหนึ่งจากรายการนี้เท่านั้น:
   - "N5"
   - "N4"
   - "N3"
   - "N2"
   - "N1"
   - "นอกเกณฑ์ JLPT (ศัพท์เฉพาะเกม/คำแสลง)"
4. การระบุคำที่คล้ายคลึง (Similar_Words): ระบุคำศัพท์หรือสำนวนภาษาญี่ปุ่นที่เกี่ยวข้อง 1-2 คำ โดยจำแนกให้ชัดว่าเป็น "คำความหมายใกล้เคียง" หรือ "คำที่รูป/เสียงคล้ายและมักสับสน" พร้อมคำแปลสั้นๆ และอธิบายจุดต่าง/วิธีใช้สั้นๆ ใน 1 ประโยค หากไม่มีคำที่คล้ายกันอย่างมีนัยสำคัญ ให้ระบุว่า "ไม่มีคำที่คล้ายคลึงชัดเจนในบริบทนี้"
5. การวิเคราะห์บริบทเกม (Game_Context_Analysis): อธิบายสั้นๆ ว่าคำนี้ทำหน้าที่อะไรในประโยคหรือสื่ออารมณ์/สถานะใดในเกม (เช่น น้ำเสียงขึงขัง สั่งการ เตือนภัย หรือคำอธิบายกลไกเกม)
6. การเรียงลำดับ: เรียงรายการผลลัพธ์จากระดับความยากน้อยไปมากตามลำดับ N5 -> N4 -> N3 -> N2 -> N1 -> นอกเกณฑ์ JLPT

ข้อความจากเกมสำหรับวิเคราะห์:
\"\"\"
{combined_text}
\"\"\"
"""

  response = client.models.generate_content(
      model="gemini-3.5-flash-lite",
      contents=prompt,
      config=types.GenerateContentConfig(
          response_mime_type="application/json",
          response_schema=response_schema,
          temperature=0.2,
      ),
  )

  if not response.text:
    raise ValueError("ไม่ได้รับข้อมูลตอบกลับจาก Gemini API")

  return json.loads(response.text)


# ---------------------------------------------------------
# 5. จัดรูปแบบตาราง Pandas DataFrame ให้อ่านง่าย กรองข้อมูล กราฟ และดาวน์โหลด
# ---------------------------------------------------------
if "vocab_df" not in st.session_state:
  st.session_state.vocab_df = None

if st.button(
    "🚀 วิเคราะห์และสร้างลิสต์คำศัพท์จากเกม",
    type="primary",
    use_container_width=True,
):
  if not api_key:
    st.error("❌ กรุณาใส่ Gemini API Key ก่อนเริ่มใช้งาน")
  elif not input_texts:
    st.warning("⚠️ กรุณาป้อนข้อความหรืออัปโหลดไฟล์ก่อนกดวิเคราะห์")
  else:
    with st.spinner(
        "🤖 Gemini กำลังวิเคราะห์คำศัพท์เกม ระดับ JLPT และคำที่คล้ายคลึง..."
    ):
      try:
        results = extract_game_vocab_with_gemini(
            input_texts, api_key, num_words, genre_focus
        )
        df_raw = pd.DataFrame(results)

        ordered_cols = [
            "JLPT_Level",
            "Japanese_Word",
            "Reading_Kana",
            "Part_of_Speech",
            "Thai_Meaning",
            "Similar_Words",
            "Game_Context_Analysis",
        ]
        existing_cols = [c for c in ordered_cols if c in df_raw.columns]
        df_clean = df_raw[existing_cols].rename(
            columns={
                "JLPT_Level": "ระดับ JLPT",
                "Japanese_Word": "คำศัพท์",
                "Reading_Kana": "คำอ่าน (คะนะ)",
                "Part_of_Speech": "ชนิดของคำ",
                "Thai_Meaning": "คำแปลตามบริบทเกม",
                "Similar_Words": "คำที่คล้ายคลึง / มักสับสน",
                "Game_Context_Analysis": "บริบทและการใช้งานในเกม",
            }
        )

        jlpt_order = {
            "N5": 1,
            "N4": 2,
            "N3": 3,
            "N2": 4,
            "N1": 5,
            "นอกเกณฑ์ JLPT (ศัพท์เฉพาะเกม/คำแสลง)": 6,
        }
        if "ระดับ JLPT" in df_clean.columns:
          df_clean["_rank"] = df_clean["ระดับ JLPT"].map(
              lambda x: jlpt_order.get(str(x).strip(), 99)
          )
          df_clean = df_clean.sort_values("_rank").drop(columns=["_rank"])

        df_clean.insert(0, "ลำดับ", range(1, len(df_clean) + 1))
        st.session_state.vocab_df = df_clean.reset_index(drop=True)

      except Exception as e:
        st.error(f"เกิดข้อผิดพลาดในการประมวลผล: {e}")

if st.session_state.vocab_df is not None and not st.session_state.vocab_df.empty:
  df_display = st.session_state.vocab_df.copy()

  st.subheader("📊 ตารางลิสต์คำศัพท์จากเกมภาษาญี่ปุ่น")

  m1, m2, m3 = st.columns(3)
  m1.metric("จำนวนคำศัพท์ทั้งหมด", f"{len(df_display)} คำ")
  m2.metric(
      "ระดับ JLPT ที่พบมากที่สุด",
      df_display["ระดับ JLPT"].mode()[0]
      if "ระดับ JLPT" in df_display.columns
      else "-",
  )
  m3.metric("ผู้จัดทำระบบ", "สิริกมล")

  if "ระดับ JLPT" in df_display.columns:
    available_levels = df_display["ระดับ JLPT"].unique().tolist()
    selected_levels = st.multiselect(
        "กรองดูเฉพาะระดับ JLPT ที่สนใจ:",
        options=available_levels,
        default=available_levels,
    )
    if selected_levels:
      df_display = df_display[df_display["ระดับ JLPT"].isin(selected_levels)]

    level_counts = df_display["ระดับ JLPT"].value_counts()
    st.caption("สัดส่วนจำนวนคำศัพท์แยกตามระดับ JLPT (ตามตัวกรองปัจจุบัน)")
    st.bar_chart(level_counts)

  df_display["ลำดับ"] = range(1, len(df_display) + 1)

  column_config_map = {
      "ลำดับ": st.column_config.NumberColumn("ลำดับ", width="small"),
      "ระดับ JLPT": st.column_config.TextColumn("ระดับ JLPT", width="small"),
      "คำศัพท์": st.column_config.TextColumn("คำศัพท์", width="medium"),
      "คำอ่าน (คะนะ)": st.column_config.TextColumn(
          "คำอ่าน (คะนะ)", width="medium"
      ),
      "ชนิดของคำ": st.column_config.TextColumn("ชนิดของคำ", width="small"),
      "คำแปลตามบริบทเกม": st.column_config.TextColumn(
          "คำแปลตามบริบทเกม", width="large"
      ),
      "คำที่คล้ายคลึง / มักสับสน": st.column_config.TextColumn(
          "คำที่คล้ายคลึง / มักสับสน", width="large"
      ),
      "บริบทและการใช้งานในเกม": st.column_config.TextColumn(
          "บริบทและการใช้งานในเกม", width="large"
      ),
  }

  st.dataframe(
      df_display,
      column_config=column_config_map,
      use_container_width=True,
      hide_index=True,
  )

  csv_data = df_display.to_csv(index=False).encode("utf-8-sig")
  st.download_button(
      label="📥 ดาวน์โหลดตารางคำศัพท์เป็นไฟล์ CSV",
      data=csv_data,
      file_name="jp_game_vocabulary_sirikamon.csv",
      mime="text/csv",
      use_container_width=True,
  )