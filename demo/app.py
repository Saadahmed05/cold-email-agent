"""Cold Email Agent, web version: the same prompts, guardrails and parsing as the CLI, in a browser."""
from __future__ import annotations

import html
import sys
from pathlib import Path
from threading import Thread

import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "skills" / "cold-email-agent" / "scripts"))
import main as agent  # the CLI module: build_prompt, lead_to_target, parse_sections, Generator

LOCAL_MODEL = "Qwen/Qwen2.5-0.5B-Instruct"
PROVIDERS = {
    "OpenRouter": ("https://openrouter.ai/api/v1", agent.DEFAULT_MODEL),
    "OpenAI": ("https://api.openai.com/v1", "gpt-4o-mini"),
}

st.set_page_config(page_title="Cold Email Agent", page_icon="✉️", layout="wide")
st.markdown("""<style>
.block-container {max-width: 1100px; padding-top: 2rem;}
.hero {padding: 1.4rem 1.6rem; border-radius: 14px; margin-bottom: 1rem; color: #fff;
       background: linear-gradient(135deg, #1b1035 0%, #3b1f73 55%, #7c3aed 100%);}
.hero h1 {color: #fff; margin: 0 0 .35rem; font-size: 2rem;}
.hero p {color: #e6dcff; margin: 0; line-height: 1.5;}
.draft {border: 1px solid #d0d7de; border-radius: 12px; padding: 1rem 1.2rem; background: #fafbfc;
        white-space: pre-wrap; line-height: 1.55;}
.label {font-size: .75rem; font-weight: 700; letter-spacing: .08em; text-transform: uppercase; color: #57606a;
        margin: .9rem 0 .3rem;}
</style>""", unsafe_allow_html=True)
st.markdown('<div class="hero"><h1>Cold Email Agent</h1><p>Describe your offer and a lead, pick one of 25 outreach '
            "templates, and get a personalised draft. The prompt tells the model not to invent facts, and the "
            "lead's email address is never sent to it. It only writes drafts; it never sends anything.</p></div>",
            unsafe_allow_html=True)


@st.cache_resource(show_spinner="Loading the built-in model (first time only, about a minute)…")
def load_local():
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer

    tok = AutoTokenizer.from_pretrained(LOCAL_MODEL)
    model = AutoModelForCausalLM.from_pretrained(LOCAL_MODEL, dtype=torch.bfloat16)
    model.eval()
    return tok, model


def stream_local(prompt: str, max_new_tokens: int = 220):
    import torch
    from transformers import TextIteratorStreamer

    tok, model = load_local()
    inputs = tok.apply_chat_template([{"role": "user", "content": prompt}], add_generation_prompt=True,
                                     return_tensors="pt", return_dict=True)
    streamer = TextIteratorStreamer(tok, skip_prompt=True, skip_special_tokens=True)
    kwargs = dict(**inputs, streamer=streamer, max_new_tokens=max_new_tokens, do_sample=True, temperature=0.7,
                  top_p=0.9, repetition_penalty=1.05, pad_token_id=tok.eos_token_id)

    def run():
        with torch.inference_mode():
            model.generate(**kwargs)

    Thread(target=run, daemon=True).start()
    yield from streamer


def generate_api(prompt: str, provider: str, key: str, model: str) -> str:
    from openai import OpenAI

    base_url, _ = PROVIDERS[provider]
    gen = agent.Generator.__new__(agent.Generator)  # reuse the CLI's error handling without reading env keys
    gen.model, gen.max_tokens = model, agent.DEFAULT_MAX_TOKENS
    gen.client = OpenAI(api_key=key, base_url=base_url, timeout=60, max_retries=1)
    return gen.generate(prompt)


templates = agent.load_templates()
left, right = st.columns([1, 1], gap="large")

with left:
    st.subheader("1. You")
    sender = st.text_input("Who is sending", "A freelance web designer")
    offer = st.text_input("What you offer", "Fast, mobile-friendly websites with online ordering")
    tone = st.selectbox("Tone", ["friendly", "casual", "professional", "corporate", "playful"])

    st.subheader("2. The lead")
    c1, c2 = st.columns(2)
    lead = {
        "name": c1.text_input("Name", "Priya Natarajan"),
        "role": c2.text_input("Role", "Founder"),
        "company": c1.text_input("Company", "Kettle & Crumb"),
        "industry": c2.text_input("Industry", "Local bakery chain"),
        "notes": st.text_input("Notes (anything true you know about them)", "Opening a third location this spring"),
    }

    st.subheader("3. Template")
    options = [None, *templates]
    choice = st.selectbox(
        "Template", options,
        format_func=lambda t: "Starter kit: subject + body + CTA + follow-up" if t is None
        else f"#{t} · {templates[t]['kind'].replace('_', ' ')} · {templates[t]['prompt']}")
    template = templates.get(choice) if choice else None
    message = ""
    if template and template["kind"] == "rewrite":
        message = st.text_area("Message to rewrite", "Hi, I build websites. Do you want one? Let me know.")

with right:
    st.subheader("4. Generate")
    engine = st.radio("Model", ["Free built-in model (Qwen2.5-0.5B: small, may get details wrong, ~30–90 s)",
                                "My own API key (better drafts)"])
    key = model_id = provider = ""
    if engine.startswith("My own"):
        provider = st.selectbox("Provider", list(PROVIDERS))
        key = st.text_input("API key", type="password", help="Used only for this request in your browser session. "
                            "It is not stored or logged.")
        model_id = st.text_input("Model", PROVIDERS[provider][1])

    target = agent.clean(agent.lead_to_target(lead))
    prompt = agent.build_prompt(agent.clean(sender), agent.clean(offer), target, agent.clean(tone), template,
                                agent.clean(message, agent.MAX_MESSAGE_LEN))
    with st.expander("Exact prompt sent to the model"):
        st.code(prompt, language="text")

    if st.button("Write draft", type="primary", use_container_width=True):
        try:
            if engine.startswith("My own"):
                if not key.strip():
                    st.error("Paste an API key, or switch to the free built-in model.")
                    st.stop()
                with st.spinner("Writing…"):
                    text = generate_api(prompt, provider, key.strip(), model_id.strip())
            else:
                st.markdown('<div class="label">Draft (streaming)</div>', unsafe_allow_html=True)
                text = st.write_stream(stream_local(prompt))
            st.session_state.draft = text
        except Exception as exc:  # noqa: BLE001 - show provider errors instead of crashing the page
            st.error(str(exc) or exc.__class__.__name__)
        else:
            st.rerun()  # redraw once so the finished draft shows only in the formatted view below

    draft = st.session_state.get("draft")
    if draft:
        parts = agent.parse_sections(draft)
        if parts["body"]:
            for label, key_ in (("Subject", "subject"), ("Body", "body"), ("Call to action", "cta"),
                                ("Follow-up", "follow_up")):
                if parts[key_]:
                    st.markdown(f'<div class="label">{label}</div><div class="draft">{html.escape(parts[key_])}'
                                "</div>", unsafe_allow_html=True)
        else:
            st.markdown(f'<div class="label">Draft</div><div class="draft">{html.escape(draft)}</div>',
                        unsafe_allow_html=True)
        st.download_button("Download draft (.txt)", draft, file_name="cold_email_draft.txt")
        st.caption("Check every draft before sending: models can still get details wrong.")

st.divider()
st.caption("Open source: [github.com/Saadahmed05/cold-email-agent](https://github.com/Saadahmed05/cold-email-agent). "
           "The command-line version adds CSV batch drafting, suppression lists and JSONL output.")
