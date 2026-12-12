import streamlit as st
import streamlit.components.v1 as components
import os
import json
import socket
import uuid
import base64
import platform
import subprocess
import ipaddress
from datetime import datetime

try:
    import feedparser
except Exception:
    feedparser = None
try:
    import requests
except Exception:
    requests = None
try:
    import psutil
except Exception:
    psutil = None
try:
    import wikipedia
except Exception:
    wikipedia = None

st.set_page_config(page_title="Jarvis MK50 - Full + Smart Home", page_icon="🤖", layout="wide")

st.markdown("""
<style>
    .stApp { background-color: #071019; color: #ffffff; font-family: 'Consolas', monospace; }
    h1, h2, h3, label { color: #8affff !important; }
    .stTabs [data-baseweb="tab-list"] { background-color: #0a1824; border-radius: 6px; padding: 4px; }
    .stTabs [data-baseweb="tab"] { color: #8affff; font-family: 'Consolas', monospace; }
    .stTabs [aria-selected="true"] { background-color: #1a2433 !important; color: #00d8ff !important; }
    .stButton>button { background-color: #1a2433; color: #8affff; border: 1px solid #00d8ff; width: 100%; }
    .stButton>button:hover { background-color: #00d8ff; color: #071019; }
    .jarvis-box { background-color: #0a1824; border: 1px solid #1a2433; padding: 12px; border-radius: 8px; }
</style>
""", unsafe_allow_html=True)

DATA_DIR = os.path.join(os.path.expanduser("~"), ".jarvis_mk50")
os.makedirs(DATA_DIR, exist_ok=True)
REMINDERS_FILE = os.path.join(DATA_DIR, "reminders.json")
TEMPLATES_FILE = os.path.join(DATA_DIR, "smart_templates.json")
NEWS_RSS = "https://news.google.com/rss?hl=en-US&gl=US&ceid=US:en"

def load_json(path, default):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default

def save_json(path, data):
    try:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
    except Exception:
        pass

if "chat_log" not in st.session_state:
    st.session_state.chat_log = [
        f"[{datetime.now().strftime('%H:%M:%S')}] SYSTEM: Jarvis MK50 starting...",
        f"[{datetime.now().strftime('%H:%M:%S')}] SYSTEM: Ready.",
        f"[{datetime.now().strftime('%H:%M:%S')}] JARVIS: Jarvis ready. Good luck!"
    ]
if "last_spoken" not in st.session_state:
    st.session_state.last_spoken = ""
if "reminders" not in st.session_state:
    st.session_state.reminders = load_json(REMINDERS_FILE, [])
if "smart_templates" not in st.session_state:
    st.session_state.smart_templates = load_json(TEMPLATES_FILE, {})
if "discovered_devices" not in st.session_state:
    st.session_state.discovered_devices = []
if "lan_results" not in st.session_state:
    st.session_state.lan_results = []

def append_chat(who, text):
    ts = datetime.now().strftime("%H:%M:%S")
    st.session_state.chat_log.append(f"[{ts}] {who}: {text}")

def speak(text):
    append_chat("JARVIS", text)
    st.session_state.last_spoken = text

if st.session_state.last_spoken:
    safe_txt = st.session_state.last_spoken.replace('"', '\\"').replace("'", "\\'").replace("\n", " ")
    components.html(f"""
        <script>
            if ('speechSynthesis' in window) {{
                window.speechSynthesis.cancel();
                var msg = new SpeechSynthesisUtterance("{safe_txt}");
                msg.rate = 1.05;
                window.speechSynthesis.speak(msg);
            }}
        </script>
    """, height=0)
    st.session_state.last_spoken = ""

MORSE_DICT = {
    'A':'.-','B':'-...','C':'-.-.','D':'-..','E':'.','F':'..-.','G':'--.',
    'H':'....','I':'..','J':'.---','K':'-.-','L':'.-..','M':'--','N':'-.',
    'O':'---','P':'.--.','Q':'--.-','R':'.-.','S':'...','T':'-','U':'..-',
    'V':'...-','W':'.--','X':'-..-','Y':'-.--','Z':'--..','1':'.----',
    '2':'..---','3':'...--','4':'....-','5':'.....','6':'-....','7':'--...',
    '8':'---..','9':'----.','0':'-----',' ':'/'
}
REVERSED_MORSE = {v: k for k, v in MORSE_DICT.items()}

def morse_encode(text):
    return ' '.join(MORSE_DICT.get(c.upper(), '?') for c in text)

def morse_decode(txt):
    return ''.join(REVERSED_MORSE.get(s, '?') for s in txt.strip().split())

def caesar_encode(text, shift):
    res = ''
    for c in text:
        if c.isalpha():
            base = ord('A') if c.isupper() else ord('a')
            res += chr((ord(c) - base + shift) % 26 + base)
        else:
            res += c
    return res

def caesar_decode(text, shift):
    return caesar_encode(text, -shift)

def atbash(text):
    res = ''
    for c in text:
        if c.isalpha():
            if c.isupper():
                res += chr(ord('Z') - (ord(c) - ord('A')))
            else:
                res += chr(ord('z') - (ord(c) - ord('a')))
        else:
            res += c
    return res

def vigenere_encrypt(plain, key):
    if not key:
        return plain
    out = []
    ki = 0
    key = key.upper()
    for c in plain:
        if c.isalpha():
            base = ord('A') if c.isupper() else ord('a')
            k = ord(key[ki % len(key)]) - ord('A')
            val = (ord(c.upper()) - ord('A') + k) % 26
            out.append(chr(val + base))
            ki += 1
        else:
            out.append(c)
    return ''.join(out)

def vigenere_decrypt(cipher_text, key):
    if not key:
        return cipher_text
    out = []
    ki = 0
    key = key.upper()
    for c in cipher_text:
        if c.isalpha():
            base = ord('A') if c.isupper() else ord('a')
            k = ord(key[ki % len(key)]) - ord('A')
            val = (ord(c.upper()) - ord('A') - k) % 26
            out.append(chr(val + base))
            ki += 1
        else:
            out.append(c)
    return ''.join(out)

def get_local_ipv4():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.settimeout(0.5)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        try:
            return socket.gethostbyname(socket.gethostname())
        except Exception:
            return "127.0.0.1"

def scan_lan():
    local_ip = get_local_ipv4()
    net = ipaddress.ip_network(local_ip + "/24", strict=False)
    hosts = [str(ip) for ip in net.hosts()][:50]
    alive = []
    plat = platform.system().lower()
    for addr in hosts:
        cmd = ["ping", "-n", "1", "-w", "150", addr] if plat == "windows" else ["ping", "-c", "1", "-W", "1", addr]
        try:
            if subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0:
                try:
                    name = socket.gethostbyaddr(addr)[0]
                except Exception:
                    name = "-"
                alive.append(f"{addr:<16} | {name}")
        except Exception:
            pass
    return alive

def ssdp_discover(timeout=2):
    results = []
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
        sock.settimeout(timeout)
        msg = '\r\n'.join([
            'M-SEARCH * HTTP/1.1',
            'HOST: 239.255.255.250:1900',
            'MAN: "ssdp:discover"',
            'MX: 1',
            'ST: ssdp:all',
            '', ''
        ]).encode('utf-8')
        sock.sendto(msg, ("239.255.255.250", 1900))
        seen = set()
        while True:
            try:
                data, addr = sock.recvfrom(2048)
            except Exception:
                break
            text = data.decode('utf-8', errors='ignore')
            ip = addr[0]
            name = next((line.split(':', 1)[1].strip() for line in text.splitlines() if line.lower().startswith("server:")), ip)
            if ip not in seen:
                seen.add(ip)
                results.append({"ip": ip, "name": name, "type": "ssdp"})
    except Exception:
        pass
    return results

def execute_http_template(name, template):
    ip = template.get("device_ip")
    method = template.get("method", "GET").upper()
    path = template.get("path", "/")
    body = template.get("body", "")
    url = f"http://{ip}{path}"
    headers = {"Content-Type": "application/json"}
    if not requests:
        append_chat("SMART", "requests library missing.")
        return
    try:
        if method == "GET":
            r = requests.get(url, timeout=5)
        elif method == "POST":
            r = requests.post(url, data=body.encode("utf-8"), headers=headers, timeout=5)
        elif method == "PUT":
            r = requests.put(url, data=body.encode("utf-8"), headers=headers, timeout=5)
        else:
            append_chat("SMART", "Unsupported HTTP method.")
            return
        append_chat("SMART", f"Template '{name}' -> {r.status_code} | {r.text[:150]}")
    except Exception as e:
        append_chat("SMART", f"Template '{name}' failed: {e}")

def process_command(text):
    lt = text.lower().strip()
    if lt.startswith("decode base64"):
        try:
            payload = text.split("decode base64", 1)[1].strip()
            speak(base64.b64decode(payload.encode()).decode())
        except Exception:
            speak("Failed to decode base64.")
    elif lt.startswith("encode base64"):
        try:
            payload = text.split("encode base64", 1)[1].strip()
            speak(base64.b64encode(payload.encode()).decode())
        except Exception:
            speak("Failed to encode base64.")
    else:
        for name, tpl in st.session_state.smart_templates.items():
            if name.lower() in lt:
                append_chat("VOICE", f"Executing template '{name}'")
                execute_http_template(name, tpl)
                return
        speak("Command received: " + text)

st.markdown("<h2 style='color:#00d8ff; margin-bottom:0;'>⚡ Jarvis MK50 - Full + Smart Home</h2>", unsafe_allow_html=True)

now_str = datetime.now().strftime("%Y-%m-%d %H:%M")
due = [r for r in st.session_state.reminders if r.get("ts") == now_str]
if due:
    for r in due:
        speak(f"Reminder: {r.get('msg')}")
        st.session_state.reminders.remove(r)
    save_json(REMINDERS_FILE, st.session_state.reminders)

col_left, col_center, col_right = st.columns([1.1, 1.1, 1.8])

with col_left:
    st.subheader("💬 Chat Log")
    st.text_area("Log", value="\n".join(st.session_state.chat_log), height=440, disabled=True, label_visibility="collapsed")

with col_center:
    st.subheader("🖥️ Dashboard")
    components.html("""
    <div style="display:flex; justify-content:center; background:#0a1824; border-radius:8px; padding:10px;">
      <canvas id="arc" width="260" height="220"></canvas>
    </div>
    <script>
      const c = document.getElementById("arc");
      const ctx = c.getContext("2d");
      let angle = 0;
      function draw() {
        ctx.clearRect(0, 0, 260, 220);
        const cx = 130, cy = 110;
        for (let i = 0; i < 3; i++) {
          let r = 35 + i * 22;
          ctx.beginPath();
          ctx.arc(cx, cy, r, 0, 2 * Math.PI);
          ctx.strokeStyle = i % 2 === 0 ? "#00d8ff" : "#005577";
          ctx.lineWidth = 2;
          ctx.stroke();

          ctx.beginPath();
          let start = (angle + i * 40) * Math.PI / 180;
          ctx.arc(cx, cy, r, start, start + Math.PI / 3);
          ctx.strokeStyle = "#8affff";
          ctx.lineWidth = 4;
          ctx.stroke();
        }
        ctx.fillStyle = "#8affff";
        ctx.font = "bold 12px Consolas";
        ctx.textAlign = "center";
        ctx.fillText("JARVIS MK50", cx, cy + 4);
        angle = (angle + 2) % 360;
        requestAnimationFrame(draw);
      }
      draw();
    </script>
    """, height=245)

    cpu = f"{psutil.cpu_percent()}%" if psutil else "N/A"
    ram = f"{psutil.virtual_memory().percent}%" if psutil else "N/A"
    now = datetime.now()
    st.markdown(f"""
    <div class="jarvis-box">
        <p style="margin:4px 0;"><b>CPU:</b> {cpu}</p>
        <p style="margin:4px 0;"><b>RAM:</b> {ram}</p>
        <p style="margin:4px 0;"><b>Time:</b> {now.strftime('%H:%M:%S')}</p>
        <p style="margin:4px 0;"><b>Date:</b> {now.strftime('%Y-%m-%d')}</p>
    </div>
    """, unsafe_allow_html=True)

with col_right:
    tabs = st.tabs(["Ciphers", "Wikipedia", "Media", "Reminders", "News", "LAN Scanner", "Smart Home"])

    with tabs[0]:
        st.subheader("🔐 Cipher Tools")
        c_method = st.selectbox("Method", ["Base64", "Caesar", "Vigenere", "Atbash", "Morse"])
        c_key = st.text_input("Key / Shift (if needed)", placeholder="e.g., 3 or NIGHT")
        c_input = st.text_input("Input Text")
        b1, b2 = st.columns(2)
        c_out = ""
        if b1.button("Encode"):
            try:
                if c_method == "Base64":
                    c_out = base64.b64encode(c_input.encode()).decode()
                elif c_method == "Caesar":
                    c_out = caesar_encode(c_input, int(c_key) if c_key.isdigit() else 3)
                elif c_method == "Vigenere":
                    c_out = vigenere_encrypt(c_input, c_key or "KEY")
                elif c_method == "Atbash":
                    c_out = atbash(c_input)
                elif c_method == "Morse":
                    c_out = morse_encode(c_input)
                append_chat("SYSTEM", f"Encode result: {c_out}")
            except Exception as e:
                st.error(f"Cipher error: {e}")
        if b2.button("Decode"):
            try:
                if c_method == "Base64":
                    c_out = base64.b64decode(c_input.encode()).decode()
                elif c_method == "Caesar":
                    c_out = caesar_decode(c_input, int(c_key) if c_key.isdigit() else 3)
                elif c_method == "Vigenere":
                    c_out = vigenere_decrypt(c_input, c_key or "KEY")
                elif c_method == "Atbash":
                    c_out = atbash(c_input)
                elif c_method == "Morse":
                    c_out = morse_decode(c_input)
                append_chat("SYSTEM", f"Decode result: {c_out}")
            except Exception as e:
                st.error(f"Cipher error: {e}")
        if c_out:
            st.code(c_out)

    with tabs[1]:
        st.subheader("🌐 Wikipedia Search")
        wiki_topic = st.text_input("Topic")
        if st.button("Search Wikipedia"):
            if not wiki_topic.strip():
                speak("Say or type a topic.")
            elif not wikipedia:
                speak("Wikipedia module not available.")
            else:
                try:
                    summary = wikipedia.summary(wiki_topic, sentences=2)
                    append_chat("WIKI", summary)
                    speak(summary)
                    st.info(summary)
                except wikipedia.exceptions.DisambiguationError:
                    speak("Ambiguous topic. Be more specific.")
                except Exception:
                    speak("Couldn't find that topic.")

    with tabs[2]:
        st.subheader("🎵 Web Music Controls")
        uploaded_audio = st.file_uploader("Upload MP3 / WAV / OGG to play", type=["mp3", "wav", "ogg"])
        if uploaded_audio:
            st.audio(uploaded_audio)
            append_chat("SYSTEM", f"Loaded audio: {uploaded_audio.name}")

    with tabs[3]:
        st.subheader("⏰ Set Reminder (YYYY-MM-DD HH:MM)")
        r_ts = st.text_input("Date & Time", value=datetime.now().strftime("%Y-%m-%d %H:%M"))
        r_msg = st.text_input("Reminder Message")
        if st.button("Add Reminder"):
            try:
                datetime.strptime(r_ts.strip(), "%Y-%m-%d %H:%M")
                st.session_state.reminders.append({"ts": r_ts.strip(), "msg": r_msg.strip()})
                save_json(REMINDERS_FILE, st.session_state.reminders)
                append_chat("SYSTEM", f"Reminder set: {r_ts} -> {r_msg}")
            except Exception:
                append_chat("SYSTEM", "Bad format. Use YYYY-MM-DD HH:MM")
        for r in st.session_state.reminders:
            st.write(f"• **{r['ts']}** : {r['msg']}")

    with tabs[4]:
        st.subheader("📰 Live News")
        if st.button("Refresh News") or "news_loaded" not in st.session_state:
            st.session_state.news_loaded = True
            if feedparser:
                feed = feedparser.parse(NEWS_RSS)
                for entry in feed.entries[:6]:
                    st.markdown(f"- [{entry.get('title', 'No title')}]({entry.get('link', '#')})")
            else:
                st.warning("Install `feedparser` to load live RSS news.")

    with tabs[5]:
        st.subheader("📡 LAN Scanner")
        col_s1, col_s2 = st.columns(2)
        if col_s1.button("Scan Local Device"):
            host = socket.gethostname()
            ip = get_local_ipv4()
            mac = ':'.join(['{:02x}'.format((uuid.getnode() >> ele) & 0xff) for ele in range(40, -8, -8)])
            st.code(f"Hostname: {host}\nIP: {ip}\nMAC: {mac}")
        if col_s2.button("Scan LAN (/24)"):
            with st.spinner("Scanning local subnet..."):
                st.session_state.lan_results = scan_lan()
        if st.session_state.lan_results:
            st.code("\n".join(st.session_state.lan_results))

    with tabs[6]:
        st.subheader("🏠 Smart Home - Device Discovery & Control")
        if st.button("Discover Devices (SSDP)"):
            st.session_state.discovered_devices = ssdp_discover(timeout=2)
            if not st.session_state.discovered_devices:
                st.warning("No SSDP devices found.")
        for d in st.session_state.discovered_devices:
            st.write(f"• **{d['name']}** — `{d['ip']}` ({d['type']})")

        with st.expander("➕ Create Command Template"):
            t_name = st.text_input("Template Name")
            t_ip = st.text_input("Device IP")
            t_method = st.selectbox("HTTP Method", ["GET", "POST", "PUT"])
            t_path = st.text_input("Path (e.g., /api/light/1/state)", value="/")
            t_body = st.text_area("JSON Body (if POST/PUT)")
            if st.button("Save Template"):
                if t_name and t_ip:
                    st.session_state.smart_templates[t_name] = {
                        "device_ip": t_ip,
                        "method": t_method,
                        "path": t_path,
                        "body": t_body
                    }
                    save_json(TEMPLATES_FILE, st.session_state.smart_templates)
                    st.success(f"Saved template '{t_name}'")

        st.markdown("**Saved Voice Templates:**")
        for t_name, t_data in st.session_state.smart_templates.items():
            c1, c2 = st.columns([3, 1])
            c1.write(f"`{t_name}` -> {t_data['method']} http://{t_data['device_ip']}{t_data['path']}")
            if c2.button("Run", key=f"run_{t_name}"):
                execute_http_template(t_name, t_data)

st.markdown("---")
cmd_col1, cmd_col2 = st.columns([5, 1])
user_cmd = cmd_col1.text_input("Global Command", placeholder="Type a command (e.g., 'encode base64 hello' or a Smart Home template name)...", label_visibility="collapsed")
if cmd_col2.button("Send") and user_cmd.strip():
    append_chat("YOU", user_cmd.strip())
    process_command(user_cmd.strip())
    st.rerun()
