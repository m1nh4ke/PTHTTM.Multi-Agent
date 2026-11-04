"""Session-scoped appearance; no process-wide Streamlit configuration changes."""


def theme_css(appearance: str) -> str:
    dark = appearance != "light"
    palette = {
        "background": "#101B24" if dark else "#FFFFFF",
        "sidebar": "#14232E" if dark else "#F2F7F7",
        "surface": "#1A2C38" if dark else "#F4F8F9",
        "text": "#E4EFF3" if dark else "#18383E",
        "muted": "#A4BAC5" if dark else "#526D76",
        "border": "#304854" if dark else "#D8E7E8",
        "accent": "#53D3C2" if dark else "#087F8C",
        "accent_text": "#10242D" if dark else "#FFFFFF",
    }
    variables = ";".join(f"--gl-{name.replace('_', '-')}: {value}" for name, value in palette.items())
    return """<style>
:root {__VARIABLES__; color-scheme: __SCHEME__;}
[data-testid="stApp"], [data-testid="stAppViewContainer"],
[data-testid="stHeader"], [data-testid="stBottom"],
[data-testid="stBottomBlockContainer"] {
    background-color: var(--gl-background) !important;
    color: var(--gl-text) !important;
}
.stMainBlockContainer {max-width: 1120px; padding-top: 2.5rem;}
h1 {letter-spacing: -.045em; font-weight: 700;}
[data-testid="stSidebar"] {
    background-color: var(--gl-sidebar) !important;
    border-right: 1px solid var(--gl-border);
    color: var(--gl-text) !important;
}
h1, h2, h3, h4, h5, h6, label,
[data-testid="stMarkdownContainer"], [data-testid="stText"],
[data-testid="stWidgetLabel"], [data-testid="stExpander"] summary,
[data-testid="stRadio"] p, [data-testid="stFileUploader"] {
    color: var(--gl-text) !important;
}
[data-testid="stText"] span, [data-testid="stExpander"] summary * {
    color: var(--gl-text) !important;
}
[data-testid="stExpander"] summary {background-color: var(--gl-background) !important;}
[data-testid="stCaptionContainer"], [data-testid="stCaptionContainer"] p {
    color: var(--gl-muted) !important;
}
[data-testid="stMarkdownContainer"] a, [data-testid="stHtml"] a {
    color: var(--gl-accent) !important;
}
[data-testid="stHtml"] {color: var(--gl-text) !important;}
[data-testid="stChatMessage"] {
    border-radius: 16px; padding: 1.2rem;
    background-color: var(--gl-surface) !important;
    color: var(--gl-text) !important;
}
[data-testid="stForm"], [data-testid="stExpander"] details,
[data-testid="stVerticalBlockBorderWrapper"] > div {
    border-color: var(--gl-border) !important;
}
[data-testid="stForm"] {border: 1px solid var(--gl-border); border-radius: 16px;}
[data-testid="stExpander"] details {background-color: var(--gl-background) !important;}
input, textarea, [data-baseweb="input"], [data-baseweb="base-input"],
[data-baseweb="textarea"], [data-baseweb="select"] > div,
[data-testid="stFileUploaderDropzone"], [role="listbox"], [role="option"] {
    background-color: var(--gl-surface) !important;
    color: var(--gl-text) !important;
    border-color: var(--gl-border) !important;
    caret-color: var(--gl-text);
}
input::placeholder, textarea::placeholder {color: var(--gl-muted) !important; opacity: 1;}
[data-baseweb="select"] span, [data-baseweb="select"] div[role="combobox"] {
    color: var(--gl-text) !important;
}
[data-baseweb="select"] > div > div {
    background-color: var(--gl-surface) !important;
    color: var(--gl-text) !important;
}
[data-baseweb="select"] svg {fill: var(--gl-text) !important;}
[data-baseweb="popover"] *, [data-baseweb="menu"] {
    background-color: var(--gl-surface) !important; color: var(--gl-text) !important;
}
button[kind="secondary"], a[kind="secondary"],
[data-testid="stBaseButton-secondary"], [data-testid="stBaseLinkButton-secondary"] {
    background-color: var(--gl-background) !important;
    color: var(--gl-text) !important;
    border-color: var(--gl-border) !important;
}
button[kind="primary"], [data-testid="stBaseButton-primary"],
[data-testid="stBaseButton-primaryFormSubmit"] {
    background-color: var(--gl-accent) !important;
    color: var(--gl-accent-text) !important;
    border-color: var(--gl-accent) !important;
}
button[kind="primary"] *, [data-testid="stBaseButton-primary"] *,
[data-testid="stBaseButton-primaryFormSubmit"] * {
    color: var(--gl-accent-text) !important;
}
button:hover, a[kind="secondary"]:hover {border-color: var(--gl-accent) !important;}
button:focus-visible, a:focus-visible, input:focus-visible, textarea:focus-visible {
    outline: 2px solid var(--gl-accent) !important; outline-offset: 2px;
}
button:disabled {opacity: .5;}
hr {border-color: var(--gl-border) !important;}
code, pre {background-color: var(--gl-surface) !important; color: var(--gl-text) !important;}
th, td {border-color: var(--gl-border) !important; color: var(--gl-text) !important;}
</style>""".replace("__VARIABLES__", variables).replace("__SCHEME__", "dark" if dark else "light")
