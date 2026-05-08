import streamlit as st
import requests
import json
import re
import os
import tempfile
from datetime import datetime

st.set_page_config(page_title="Fact Checker", page_icon="🔍", layout="wide")

st.markdown("""
<style>
    .stApp { background-color: #0f172a; }
    .stMarkdown { color: #e2e8f0; }
    .claim-box { background: #1e293b; border-left: 4px solid #3b82f6; padding: 1rem; border-radius: 0.5rem; margin: 1rem 0; }
    .verdict-true { color: #4ade80; font-weight: bold; }
    .verdict-false { color: #f87171; font-weight: bold; }
    .verdict-mixed { color: #fbbf24; font-weight: bold; }
    .verdict-unverified { color: #94a3b8; font-weight: bold; }
    .source-card { background: #1e293b; padding: 0.75rem; border-radius: 0.5rem; margin: 0.5rem 0; border: 1px solid #334155; }
    .source-verified { border-left: 3px solid #4ade80; }
    .source-unverified { border-left: 3px solid #94a3b8; opacity: 0.6; }
    .video-card { background: #1e293b; padding: 1rem; border-radius: 0.5rem; margin: 0.5rem 0; border: 1px solid #334155; }
    .platform-badge { display: inline-block; padding: 0.25rem 0.75rem; border-radius: 1rem; font-size: 0.85rem; margin-right: 0.5rem; }
    .badge-youtube { background: #cc0000; color: white; }
    .badge-tiktok { background: #000000; color: white; border: 1px solid #ff0050; }
    .badge-instagram { background: linear-gradient(45deg, #f09433, #e6683c, #dc2743, #cc2366, #bc1888); color: white; }
    .badge-facebook { background: #1877f2; color: white; }
    .badge-twitter { background: #1da1f2; color: white; }
    .badge-other { background: #475569; color: white; }
    .step-box { background: #1e293b; padding: 1rem; border-radius: 0.5rem; margin: 0.5rem 0; border-left: 3px solid #3b82f6; }
    h1, h2, h3, h4 { color: #f1f5f9 !important; }
    .stTextInput > div > div > input { background-color: #1e293b; color: #e2e8f0; }
    .stTextArea > div > div > textarea { background-color: #1e293b; color: #e2e8f0; }
</style>
""", unsafe_allow_html=True)

st.title("🔍 Fact Checker")
st.markdown("Verify claims using **only reputable, verifiable sources** — no user-generated content, no blogs, no social media posts as evidence.")

if "history" not in st.session_state:
    st.session_state.history = []

# ============================================================
# TRUSTED SOURCES ONLY — no user-generated content
# ============================================================

TRUSTED_DOMAINS = {
    # Wire services & news agencies
    "reuters.com", "apnews.com", "afp.com", "bloomberg.com",
    # US newspapers of record
    "nytimes.com", "washingtonpost.com", "wsj.com", "latimes.com",
    "usatoday.com", "chicagotribune.com", "bostonglobe.com",
    # UK & international newspapers
    "bbc.com", "bbc.co.uk", "theguardian.com", "ft.com",
    "economist.com", "telegraph.co.uk", "independent.co.uk",
    # International news
    "aljazeera.com", "dw.com", "france24.com", "nhk.or.jp",
    "scmp.com", "abc.net.au", "cbc.ca", "globeandmail.com",
    # US broadcast networks
    "nbcnews.com", "cbsnews.com", "abcnews.go.com", "cnn.com",
    "pbs.org", "npr.org",
    # US government
    "cdc.gov", "who.int", "nih.gov", "fda.gov", "whitehouse.gov",
    "state.gov", "congress.gov", "supremecourt.gov", "census.gov",
    "bls.gov", "fbi.gov", "ssa.gov", "irs.gov", "va.gov",
    "hhs.gov", "epa.gov", "dot.gov", "dos.gov", "dod.gov",
    "justice.gov", "ed.gov", "usda.gov", "doi.gov", "dol.gov",
    "sec.gov", "fcc.gov", "fec.gov", "gao.gov", "ncep.noaa.gov",
    "noaa.gov", "nasa.gov", "nsf.gov", "ntia.gov",
    # International institutions
    "un.org", "worldbank.org", "imf.org", "oecd.org", "nato.int",
    "europa.eu", "who.int", "unicef.org", "unhcr.org",
    # Fact-checking organizations (editorial, not user-generated)
    "politifact.com", "factcheck.org", "snopes.com", "fullfact.org",
    "reuters.com/fact-check", "apnews.com/ap-fact-check",
    # Science & medical journals (peer-reviewed)
    "nature.com", "science.org", "nejm.org", "thelancet.com",
    "bmj.com", "jamanetwork.com", "pnas.org", "plos.org",
    "cell.com", "sciencedirect.com", "springer.com",
    # Legal & court systems
    "law.cornell.edu", "uscourts.gov", "oyez.org", "justia.com",
    # Data & statistics (official)
    "statista.com", "ourworldindata.org", "data.gov", "data.cdc.gov",
    "kff.org", "pewresearch.org", "census.gov",
}

# Domains explicitly BLOCKED (user-generated content)
BLOCKED_DOMAINS = {
    "reddit.com", "medium.com", "quora.com", "wikipedia.org",
    "wikimedia.org", "youtube.com", "tiktok.com", "instagram.com",
    "facebook.com", "twitter.com", "x.com", "tumblr.com",
    "pinterest.com", "linkedin.com", "buzzfeed.com", "huffpost.com",
    "dailykos.com", "breitbart.com", "infowars.com", "zerohedge.com",
    "beforeitsnews.com", "naturalnews.com", "newsmax.com",
    "oann.com", "rt.com", "sputniknews.com", "presstv.ir",
    "substack.com", "wordpress.com", "blogspot.com", "livejournal.com",
    "fandom.com", "wikia.com", "answers.yahoo.com",
    "stackexchange.com", "stackoverflow.com", "superuser.com",
    "4chan.org", "8chan.org", "parler.com", "gab.com",
    "truthsocial.com", "threads.net", "mastodon.social",
}


def is_trusted(url):
    url_lower = url.lower()
    for d in BLOCKED_DOMAINS:
        if d in url_lower:
            return False
    for d in TRUSTED_DOMAINS:
        if d in url_lower:
            return True
    return False


def is_blocked(url):
    url_lower = url.lower()
    for d in BLOCKED_DOMAINS:
        if d in url_lower:
            return True
    return False


def get_serper_key():
    key = os.environ.get("SERPER_API_KEY", "")
    if key:
        return key
    env_path = os.path.expanduser("~/.openclaw/workspace/job-scout/.env")
    if os.path.exists(env_path):
        with open(env_path) as f:
            for line in f:
                if line.startswith("SERPER_API_KEY="):
                    return line.strip().split("=", 1)[1].strip('"').strip("'")
    return ""


def search_web_trusted(query, num_results=8):
    """Search web but ONLY return trusted, reputable sources"""
    api_key = get_serper_key()
    if not api_key:
        st.warning("No Serper API key found.")
        return [], []
    try:
        headers = {"X-API-KEY": api_key, "Content-Type": "application/json"}
        payload = {"q": f"{query} site:reuters.com OR site:apnews.com OR site:bbc.com OR site:nytimes.com OR site:washingtonpost.com OR site:cnn.com OR site:nbcnews.com OR site:abcnews.go.com OR site:cbsnews.com OR site:npr.org OR site:pbs.org OR site:politifact.com OR site:factcheck.org OR site:snopes.com OR site:cdc.gov OR site:who.int OR site:nih.gov OR site:nature.com OR site:science.org OR site:thelancet.com OR site:nejm.org OR site:ft.com OR site:theguardian.com OR site:wsj.com OR site:economist.com OR site:aljazeera.com OR site:dw.com OR site:bloomberg.com OR site:france24.com OR site:bbc.co.uk OR site:usatoday.com OR site:latimes.com OR site:ourworldindata.org OR site:pewresearch.org OR site:kff.org OR site:statista.com OR site:un.org OR site:worldbank.org OR site:gao.gov OR site:fda.gov OR site:congress.gov OR site:supremecourt.gov OR site:census.gov OR site:bls.gov OR site:fullfact.org OR site:jamanetwork.com OR site:bmj.com OR site:cell.com OR site:pnas.org OR site:sec.gov OR site:fcc.gov OR site:law.cornell.edu OR site:oyez.org",
                   "num": num_results}
        resp = requests.post("https://google.serper.dev/search", json=payload, headers=headers, timeout=10)
        if resp.status_code == 200:
            trusted = []
            data = resp.json()
            for r in data.get("organic", []):
                url = r.get("link", "")
                if is_trusted(url):
                    trusted.append({"title": r.get("title", ""), "snippet": r.get("snippet", ""), "url": url, "verified": True})
            return trusted, []
    except Exception as e:
        st.error(f"Search error: {e}")
    return [], []


def search_web_broad(query, num_results=10):
    """Broad search, then filter: trusted kept, blocked removed, rest flagged"""
    api_key = get_serper_key()
    if not api_key:
        return [], [], []
    try:
        headers = {"X-API-KEY": api_key, "Content-Type": "application/json"}
        payload = {"q": query, "num": num_results * 2}
        resp = requests.post("https://google.serper.dev/search", json=payload, headers=headers, timeout=10)
        if resp.status_code == 200:
            trusted, questionable, blocked = [], [], []
            data = resp.json()
            for r in data.get("organic", []):
                url = r.get("link", "")
                entry = {"title": r.get("title", ""), "snippet": r.get("snippet", ""), "url": url}
                if is_blocked(url):
                    blocked.append(entry)
                elif is_trusted(url):
                    trusted.append({**entry, "verified": True})
                else:
                    questionable.append({**entry, "verified": False})
            return trusted, questionable, blocked
    except Exception as e:
        st.error(f"Search error: {e}")
    return [], [], []


def detect_platform(url):
    url_lower = url.lower()
    platforms = {
        "youtube": ["youtube.com", "youtu.be"],
        "tiktok": ["tiktok.com", "vm.tiktok.com"],
        "instagram": ["instagram.com", "instagr.am"],
        "facebook": ["facebook.com", "fb.watch", "fb.com"],
        "twitter": ["twitter.com", "x.com"],
        "reddit": ["reddit.com"],
        "vimeo": ["vimeo.com"],
        "rumble": ["rumble.com"],
        "other": [],
    }
    for platform, domains in platforms.items():
        if platform == "other":
            continue
        if any(d in url_lower for d in domains):
            return platform
    return "other"


def get_platform_badge(platform):
    badges = {
        "youtube": '<span class="platform-badge badge-youtube">▶️ YouTube</span>',
        "tiktok": '<span class="platform-badge badge-tiktok">🎵 TikTok</span>',
        "instagram": '<span class="platform-badge badge-instagram">📸 Instagram</span>',
        "facebook": '<span class="platform-badge badge-facebook">📘 Facebook</span>',
        "twitter": '<span class="platform-badge badge-twitter">🐦 X/Twitter</span>',
        "other": '<span class="platform-badge badge-other">🔗 Other</span>',
    }
    return badges.get(platform, badges["other"])


def download_audio(video_url):
    tmpdir = tempfile.mkdtemp()
    output_template = os.path.join(tmpdir, "audio.%(ext)s")
    ydl_opts = {
        "format": "bestaudio/best",
        "outtmpl": output_template,
        "postprocessors": [{"key": "FFmpegExtractAudio", "preferredcodec": "wav"}],
        "postprocessor_args": ["-ar", "16000", "-ac", "1"],
        "quiet": True,
        "no_warnings": True,
    }
    try:
        import yt_dlp
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(video_url, download=True)
            title = info.get("title", "Unknown Video")
            description = info.get("description", "")
            duration = info.get("duration", 0)
            channel = info.get("channel", info.get("uploader", ""))
            audio_path = os.path.join(tmpdir, "audio.wav")
            if not os.path.exists(audio_path):
                for ext in ["mp3", "m4a", "ogg", "webm"]:
                    alt = os.path.join(tmpdir, f"audio.{ext}")
                    if os.path.exists(alt):
                        audio_path = alt
                        break
            if os.path.exists(audio_path):
                return {"success": True, "audio_path": audio_path, "title": title, "description": description, "duration": duration, "channel": channel, "tmpdir": tmpdir}
            return {"success": False, "error": "Audio file not found after download", "tmpdir": tmpdir}
    except Exception as e:
        return {"success": False, "error": str(e), "tmpdir": tmpdir}


def transcribe_audio(audio_path):
    try:
        import whisper
        model = whisper.load_model("base")
        result = model.transcribe(audio_path)
        return {"success": True, "text": result["text"], "language": result.get("language", "unknown")}
    except Exception as e:
        return {"success": False, "error": str(e)}


def format_timestamp(seconds):
    mins, secs = divmod(int(seconds), 60)
    hrs, mins = divmod(mins, 60)
    return f"{hrs}:{mins:02d}:{secs:02d}" if hrs > 0 else f"{mins}:{secs:02d}"


def extract_claims_with_ai(transcript, video_title="", platform=""):
    prompt = f"""Analyze this video transcript and extract specific, verifiable factual claims that can be fact-checked. Focus on concrete statements (statistics, dates, names, events, scientific claims, health claims, historical claims). Skip opinions, predictions, and vague statements.

Platform: {platform}
Video Title: {video_title}

Transcript:
{transcript[:8000]}

Respond in this exact JSON format:
{{
  "summary": "One sentence summary of the video's topic",
  "claims": ["Specific claim 1 that can be verified", "Specific claim 2 that can be verified"]
}}"""

    try:
        resp = requests.post(
            "http://localhost:11434/api/generate",
            json={"model": "glm-5.1:cloud", "prompt": prompt, "stream": False, "options": {"temperature": 0.1}},
            timeout=120
        )
        if resp.status_code == 200:
            result = resp.json()
            text = result.get("response", "")
            json_match = re.search(r'\{[^{}]*(?:\{[^{}]*\}[^{}]*)*\}', text, re.DOTALL)
            if json_match:
                return json.loads(json_match.group())
    except Exception as e:
        st.error(f"AI extraction error: {e}")
    return None


def format_sources(sources, max_sources=5):
    text = ""
    for i, s in enumerate(sources[:max_sources], 1):
        badge = "TRUSTED" if s.get("verified") else "UNVERIFIED"
        text += f"\n{i}. [{badge}] {s['title']} ({s['url']})\n   {s['snippet']}"
    return text


def analyze_single(claim, sources):
    """Mode 1: Check each claim independently against its own sources"""
    sources_text = format_sources(sources)
    prompt = f"""You are a rigorous fact-checker. Analyze this claim against ONLY the provided trusted sources. Give MORE weight to TRUSTED sources (news agencies, government, peer-reviewed journals). If only UNVERIFIED sources exist, mark UNVERIFIED.

CLAIM: "{claim}"

SOURCES:{sources_text}

Respond in JSON:
{{
  "verdict": "TRUE|FALSE|MIXED|UNVERIFIED",
  "confidence": 0-100,
  "summary": "One sentence",
  "analysis": "2-3 sentences citing sources by name",
  "key_findings": ["finding 1", "finding 2"],
  "nuances": "Caveats",
  "source_quality": "HIGH|MEDIUM|LOW"
}}"""
    try:
        resp = requests.post("http://localhost:11434/api/generate", json={"model": "glm-5.1:cloud", "prompt": prompt, "stream": False, "options": {"temperature": 0.1}}, timeout=120)
        if resp.status_code == 200:
            text = resp.json().get("response", "")
            m = re.search(r'\{[^{}]*(?:\{[^{}]*\}[^{}]*)*\}', text, re.DOTALL)
            if m:
                return json.loads(m.group())
    except Exception as e:
        st.error(f"AI error: {e}")
    return None


def analyze_context(claims, all_sources):
    """Mode 2: Check all claims together as context — does the overall narrative hold up?"""
    claims_text = "\n".join([f"{i+1}. {c}" for i, c in enumerate(claims)])
    sources_text = format_sources(all_sources, max_sources=8)
    prompt = f"""You are a rigorous fact-checker analyzing an ENTIRE NARRATIVE, not just isolated claims. Consider how claims relate to each other and whether the overall story is consistent or misleading.

CLAIMS (in order):
{claims_text}

ALL SOURCES:{sources_text}

Respond in JSON:
{{
  "narrative_verdict": "TRUE|FALSE|MIXED|MISLEADING|UNVERIFIED",
  "narrative_confidence": 0-100,
  "narrative_analysis": "How the claims work together as a story. Does the framing mislead even if individual claims are technically true?",
  "claim_ratings": [
    {{"claim": "claim text", "verdict": "TRUE|FALSE|MIXED|UNVERIFIED", "context_note": "How this claim functions within the broader narrative"}}
  ],
  "overall_assessment": "Final verdict on the full narrative with context"
}}"""
    try:
        resp = requests.post("http://localhost:11434/api/generate", json={"model": "glm-5.1:cloud", "prompt": prompt, "stream": False, "options": {"temperature": 0.1}}, timeout=180)
        if resp.status_code == 200:
            text = resp.json().get("response", "")
            m = re.search(r'\{[^{}]*(?:\{[^{}]*\}[^{}]*)*\}', text, re.DOTALL)
            if m:
                return json.loads(m.group())
    except Exception as e:
        st.error(f"AI error: {e}")
    return None


def analyze_cross_check(claim, claim_sources, context_result=None):
    """Mode 3: Cross-check a single claim with the broader context"""
    sources_text = format_sources(claim_sources)
    context_note = ""
    if context_result:
        context_note = f"\nBROADER CONTEXT: {context_result.get('overall_assessment', '')}"""
    prompt = f"""You are a rigorous fact-checker doing a CROSS-CHECK. Verify this claim both on its own merits AND in relation to the broader context provided. Does the claim hold up when you consider the bigger picture?

CLAIM: "{claim}"

SOURCES:{sources_text}{context_note}

Respond in JSON:
{{
  "verdict": "TRUE|FALSE|MIXED|UNVERIFIED|MISLEADING",
  "confidence": 0-100,
  "summary": "One sentence",
  "standalone_analysis": "Analysis of this claim alone",
  "context_analysis": "How this claim holds up in broader context — is it misleading even if technically true?",
  "key_findings": ["finding 1", "finding 2"],
  "nuances": "Caveats and context",
  "source_quality": "HIGH|MEDIUM|LOW"
}}"""
    try:
        resp = requests.post("http://localhost:11434/api/generate", json={"model": "glm-5.1:cloud", "prompt": prompt, "stream": False, "options": {"temperature": 0.1}}, timeout=120)
        if resp.status_code == 200:
            text = resp.json().get("response", "")
            m = re.search(r'\{[^{}]*(?:\{[^{}]*\}[^{}]*)*\}', text, re.DOTALL)
            if m:
                return json.loads(m.group())
    except Exception as e:
        st.error(f"AI error: {e}")
    return None


def display_result(claim, standalone, cross_check=None, context=None):
    """Display results from all 3 analysis modes"""
    if not standalone:
        # Context-only display
        if context:
            ctx_v = context.get("narrative_verdict", "UNVERIFIED").upper()
            ctx_c = context.get("narrative_confidence", 0)
            ctx_emoji = {"TRUE": "✅", "FALSE": "❌", "MIXED": "⚠️", "MISLEADING": "🚨", "UNVERIFIED": "❓"}.get(ctx_v, "❓")
            st.markdown(f'<div class="claim-box"><h3>{ctx_emoji} Context: {ctx_v} ({ctx_c}%)</h3><p>{context.get("narrative_analysis", "")}</p></div>', unsafe_allow_html=True)
            st.write(f"**Overall:** {context.get('overall_assessment', '')}")
            if context.get("claim_ratings"):
                st.subheader("📋 Claim Ratings in Context")
                for cr in context["claim_ratings"]:
                    cr_v = cr.get("verdict", "UNVERIFIED").upper()
                    cr_emoji = {"TRUE": "✅", "FALSE": "❌", "MIXED": "⚠️", "UNVERIFIED": "❓"}.get(cr_v, "❓")
                    st.markdown(f"- {cr_emoji} **{cr_v}** — {cr.get('claim', '')[:100]}")
                    if cr.get('context_note'):
                        st.caption(f"  Context: {cr['context_note']}")
            return {"claim": claim, "verdict": ctx_v, "confidence": ctx_c, "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M")}
        return None

    verdict = standalone.get("verdict", "UNVERIFIED").upper()
    confidence = standalone.get("confidence", 0)
    source_quality = standalone.get("source_quality", "UNKNOWN")
    verdict_class = {"TRUE": "verdict-true", "FALSE": "verdict-false", "MIXED": "verdict-mixed", "UNVERIFIED": "verdict-unverified", "MISLEADING": "verdict-false"}.get(verdict, "verdict-unverified")
    verdict_emoji = {"TRUE": "✅", "FALSE": "❌", "MIXED": "⚠️", "UNVERIFIED": "❓", "MISLEADING": "🚨"}.get(verdict, "❓")

    # --- Standalone verdict ---
    col1, col2, col3 = st.columns([2, 1, 1])
    with col1:
        st.markdown(f'<div class="claim-box"><h3>{verdict_emoji} <span class="{verdict_class}">{verdict}</span></h3><p>{standalone.get("summary", "")}</p></div>', unsafe_allow_html=True)
    with col2:
        st.metric("Confidence", f"{confidence}%")
    with col3:
        q = {"HIGH": "🟢", "MEDIUM": "🟡", "LOW": "🔴"}.get(source_quality, "⚪")
        st.metric("Source Quality", f"{q} {source_quality}")

    # --- Standalone analysis ---
    st.subheader("📋 Standalone Analysis")
    st.write(standalone.get("analysis", ""))
    findings = standalone.get("key_findings", [])
    if findings:
        for f in findings:
            st.markdown(f"• {f}")
    nuances = standalone.get("nuances", "")
    if nuances:
        st.markdown(f"⚠️ {nuances}")

    # --- Context analysis (if available) ---
    if context:
        st.markdown("---")
        ctx_v = context.get("narrative_verdict", "UNVERIFIED").upper()
        ctx_c = context.get("narrative_confidence", 0)
        ctx_emoji = {"TRUE": "✅", "FALSE": "❌", "MIXED": "⚠️", "MISLEADING": "🚨", "UNVERIFIED": "❓"}.get(ctx_v, "❓")
        st.subheader(f"🔗 Context Analysis — {ctx_emoji} {ctx_v} ({ctx_c}%)")
        st.write(context.get("narrative_analysis", ""))
        st.write(f"**Overall:** {context.get('overall_assessment', '')}")

    # --- Cross-check (if available) ---
    if cross_check:
        st.markdown("---")
        cc_v = cross_check.get("verdict", "UNVERIFIED").upper()
        cc_c = cross_check.get("confidence", 0)
        cc_emoji = {"TRUE": "✅", "FALSE": "❌", "MIXED": "⚠️", "MISLEADING": "🚨", "UNVERIFIED": "❓"}.get(cc_v, "❓")
        st.subheader(f"🔀 Cross-Check — {cc_emoji} {cc_v} ({cc_c}%)")
        st.write(cross_check.get("context_analysis", ""))
        cc_findings = cross_check.get("key_findings", [])
        if cc_findings:
            for f in cc_findings:
                st.markdown(f"• {f}")

    return {"claim": claim, "verdict": verdict, "confidence": confidence, "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M")}


def cleanup_temp(tmpdir):
    try:
        if tmpdir and os.path.exists(tmpdir):
            for f in os.listdir(tmpdir):
                os.remove(os.path.join(tmpdir, f))
            os.rmdir(tmpdir)
    except:
        pass


# ============================================================
# UI TABS
# ============================================================

tab1, tab2 = st.tabs(["📝 Text Claim", "🎬 Video Fact Check"])

with tab1:
    claim = st.text_area("Enter a claim to fact-check:", height=100, placeholder="e.g., 'The WHO declared mpox a global health emergency in 2024'", key="text_claim")
    
    analysis_mode = st.radio(
        "How should we analyze this?",
        ["📋 Standalone — check this claim on its own",
         "🔗 As Context — analyze as part of a broader narrative",
         "🔀 Both — standalone + cross-check with context (recommended)"],
        index=2,
        key="analysis_mode"
    )
    check_btn = st.button("🔍 Fact Check", type="primary", key="text_check")

    if check_btn and claim:
        # Search sources once
        with st.spinner("🔍 Searching trusted sources..."):
            trusted, _ = search_web_trusted(f"fact check {claim}")
            if not trusted:
                trusted, _ = search_web_trusted(claim)
            if not trusted:
                st.warning("⚠️ No trusted sources found.")
                trusted, _, _ = search_web_broad(f"fact check {claim}")
                trusted = [s for s in trusted if s.get("verified")]

        standalone = None
        context = None
        cross_check = None

        mode_str = str(analysis_mode)
        run_standalone = "Standalone" in mode_str or "Both" in mode_str
        run_context = "As Context" in mode_str or "Both" in mode_str
        run_cross = "Both" in mode_str

        if run_standalone:
            with st.spinner("📋 Checking claim independently..."):
                standalone = analyze_single(claim, trusted)

        if run_context:
            with st.spinner("🔗 Analyzing as broader narrative..."):
                all_src, _ = search_web_trusted(claim)
                context = analyze_context([claim], all_src if all_src else trusted)

        if run_cross and standalone:
            with st.spinner("🔀 Cross-checking with context..."):
                cross_check = analyze_cross_check(claim, trusted, context)

        st.markdown("---")
        results_shown = False
        
        if standalone:
            entry = display_result(claim, standalone, cross_check, context)
            if entry:
                st.session_state.history.insert(0, entry)
                results_shown = True
        
        if context and (not standalone or run_context):
            if results_shown:
                st.markdown("---")
            ctx_v = context.get("narrative_verdict", "UNVERIFIED").upper()
            ctx_c = context.get("narrative_confidence", 0)
            ctx_emoji = {"TRUE": "✅", "FALSE": "❌", "MIXED": "⚠️", "MISLEADING": "🚨", "UNVERIFIED": "❓"}.get(ctx_v, "❓")
            st.markdown(f'<div class="claim-box"><h3>{ctx_emoji} Context Analysis: {ctx_v} ({ctx_c}%)</h3><p>{context.get("narrative_analysis", "")}</p></div>', unsafe_allow_html=True)
            st.write(f"**Overall Assessment:** {context.get('overall_assessment', '')}")
            if context.get("claim_ratings"):
                st.subheader("📋 Claims in Context")
                for cr in context["claim_ratings"]:
                    cr_v = cr.get("verdict", "UNVERIFIED").upper()
                    cr_emoji = {"TRUE": "✅", "FALSE": "❌", "MIXED": "⚠️", "UNVERIFIED": "❓"}.get(cr_v, "❓")
                    st.markdown(f"- {cr_emoji} **{cr_v}** — {cr.get('claim', '')[:100]}")
                    if cr.get('context_note'):
                        st.caption(f"  Context: {cr['context_note']}")
            if not standalone:
                st.session_state.history.insert(0, {"claim": claim, "verdict": ctx_v, "confidence": ctx_c, "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M")})
            results_shown = True
        
        if trusted and results_shown:
            st.subheader("📚 Trusted Sources")
            for s in trusted[:5]:
                st.markdown(f'<div class="source-card source-verified">✅ {s["title"]}<br><small>{s["snippet"]}</small><br><a href="{s["url"]}" target="_blank">{s["url"][:80]}</a></div>', unsafe_allow_html=True)
        
        if not results_shown:
            st.error("Could not analyze. Make sure Ollama is running with glm-5.1:cloud.")

with tab2:
    st.markdown("Paste **any video URL** — audio is downloaded, transcribed locally, and fact-checked against **reputable sources only**.")

    video_url = st.text_input("Video URL:", placeholder="https://youtube.com/... or https://tiktok.com/... or any video URL", key="video_url")

    if video_url:
        platform = detect_platform(video_url)
        badge = get_platform_badge(platform)
        st.markdown(f'{badge} Detected: **{platform.title()}**')

    video_mode = st.radio(
        "How should we analyze the video?",
        ["📋 Separate — check each claim independently",
         "🔗 As Context — analyze all claims as a connected narrative",
         "🔀 Both — individual + context cross-check (recommended)"],
        index=2,
        key="video_analysis_mode"
    )

    if st.button("🎬 Download, Transcribe & Fact Check", type="primary", key="video_check") and video_url:
        tmpdir = None
        try:
            st.markdown('<div class="step-box">📥 <strong>Step 1:</strong> Downloading audio...</div>', unsafe_allow_html=True)
            with st.spinner("Downloading audio..."):
                dl = download_audio(video_url)
                tmpdir = dl.get("tmpdir")

            if not dl["success"]:
                st.error(f"❌ Download failed: {dl['error']}")
            else:
                title = dl["title"]
                duration = dl["duration"]
                channel = dl.get("channel", "")
                st.markdown(f'<div class="video-card">{badge}<br><strong>{title}</strong><br><small>Channel: {channel} | Duration: {format_timestamp(duration) if duration else "Unknown"}</small></div>', unsafe_allow_html=True)

                st.markdown('<div class="step-box">🎙️ <strong>Step 2:</strong> Transcribing with local Whisper AI...</div>', unsafe_allow_html=True)
                with st.spinner("Transcribing (may take a minute for longer videos)..."):
                    tr = transcribe_audio(dl["audio_path"])

                # Delete audio immediately after transcription
                cleanup_temp(tmpdir)
                tmpdir = None

                if not tr["success"]:
                    st.error(f"❌ Transcription failed: {tr['error']}")
                else:
                    transcript = tr["text"]
                    lang = tr.get("language", "unknown")
                    st.success(f"✅ Transcription complete — {len(transcript)} chars, language: {lang}. Audio deleted.")

                    with st.expander("📄 Full Transcript", expanded=False):
                        st.text(transcript[:5000] + ("..." if len(transcript) > 5000 else ""))

                    st.markdown('<div class="step-box">🤖 <strong>Step 3:</strong> Extracting verifiable claims...</div>', unsafe_allow_html=True)
                    with st.spinner("AI identifying factual claims..."):
                        claims_result = extract_claims_with_ai(transcript, title, platform)

                    if not claims_result:
                        st.error("Could not extract claims.")
                    else:
                        st.subheader("📋 Video Summary")
                        st.write(claims_result.get("summary", ""))
                        claims = claims_result.get("claims", [])
                        if not claims:
                            st.warning("No verifiable claims found.")
                        else:
                            st.subheader(f"🔎 {len(claims)} Claims Identified")
                            for i, c in enumerate(claims):
                                st.markdown(f"**{i+1}.** {c}")

                            st.markdown('<div class="step-box">🔍 <strong>Step 4:</strong> Fact-checking against trusted sources only...</div>', unsafe_allow_html=True)
                            st.markdown("---")
                            st.subheader("📊 Fact-Check Results")

                            all_results = []
                            progress = st.progress(0)

                            vmode_str = str(video_mode)
                            v_run_separate = "Separate" in vmode_str or "Both" in vmode_str
                            v_run_context = "As Context" in vmode_str or "Both" in vmode_str

                            for i, claim in enumerate(claims):
                                progress.progress((i + 1) / len(claims))
                                with st.spinner(f"Checking claim {i+1}/{len(claims)}..."):
                                    trusted, _ = search_web_trusted(f"fact check {claim}")
                                    if not trusted:
                                        trusted, _ = search_web_trusted(claim)
                                    
                                    standalone = None
                                    cross_check = None
                                    if v_run_separate:
                                        standalone = analyze_single(claim, trusted)
                                    if v_run_separate and v_run_context and standalone:
                                        cross_check = analyze_cross_check(claim, trusted)

                                if standalone:
                                    st.markdown(f"#### Claim {i+1}: {claim}")
                                    entry = display_result(claim, standalone, cross_check)
                                    all_results.append(entry)
                                    st.markdown("---")

                            if all_results:
                                st.subheader("📊 Overall Video Rating")
                                cols = st.columns(4)
                                verdicts = [r["verdict"] for r in all_results]
                                cols[0].metric("✅ True", verdicts.count("TRUE"))
                                cols[1].metric("❌ False", verdicts.count("FALSE"))
                                cols[2].metric("⚠️ Mixed", verdicts.count("MIXED"))
                                cols[3].metric("❓ Unverified", verdicts.count("UNVERIFIED"))

                                avg_conf = sum(r["confidence"] for r in all_results) / len(all_results)
                                st.metric("Average Confidence", f"{avg_conf:.0f}%")

                                false_pct = verdicts.count("FALSE") / len(verdicts)
                                true_pct = verdicts.count("TRUE") / len(verdicts)
                                if false_pct > 0.5:
                                    st.error(f"🚨 **Mostly FALSE** — {verdicts.count('FALSE')}/{len(verdicts)} claims contradicted by trusted sources")
                                elif true_pct > 0.5:
                                    st.success(f"✅ **Mostly ACCURATE** — {verdicts.count('TRUE')}/{len(verdicts)} claims supported by trusted sources")
                                elif verdicts.count("MIXED") > 0:
                                    st.warning("⚠️ **MIXED accuracy** — some claims true, some misleading")
                                else:
                                    st.info("❓ **Mostly UNVERIFIED** — insufficient trusted sources")

                                st.session_state.history = all_results + st.session_state.history

                                # Mode 2: Context analysis for all claims together
                                st.markdown("---")
                                st.subheader("\U0001f517 Context Analysis — Full Narrative")
                                with st.spinner("Analyzing claims as a connected narrative..."):
                                    all_src, _ = search_web_trusted(title if title else " ")
                                    context = analyze_context(claims, all_src if all_src else trusted)
                                    if context:
                                        ctx_v = context.get("narrative_verdict", "UNVERIFIED").upper()
                                        ctx_c = context.get("narrative_confidence", 0)
                                        ctx_emoji = {"TRUE": "\u2705", "FALSE": "\u274c", "MIXED": "\u26a0\ufe0f", "MISLEADING": "\U0001f6e8\ufe0f", "UNVERIFIED": "\u2753"}.get(ctx_v, "\u2753")
                                        st.markdown(f"**{ctx_emoji} Narrative Verdict: {ctx_v} ({ctx_c}%)**")
                                        st.write(context.get("narrative_analysis", ""))
                                        st.write(f"**Overall:** {context.get('overall_assessment', '')}")
        finally:
            if tmpdir:
                cleanup_temp(tmpdir)


with st.sidebar:
    st.header("📜 History")
    if st.session_state.history:
        for h in st.session_state.history[:20]:
            verdict_emoji = {"TRUE": "✅", "FALSE": "❌", "MIXED": "⚠️", "UNVERIFIED": "❓"}.get(h["verdict"], "❓")
            st.markdown(f'{verdict_emoji} **{h["verdict"]}** ({h["confidence"]}%) — {h["timestamp"]}')
            st.caption(f'"{h["claim"][:80]}..."')
            st.divider()
    else:
        st.info("No fact checks yet.")

    st.markdown("---")
    st.markdown('<div style="text-align: center; padding: 0.5rem; font-size: 0.8rem; color: #64748b;">🔍 Only using trusted sources<br>🗑️ Audio deleted after use</div>', unsafe_allow_html=True)


