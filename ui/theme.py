"""Shared visual style and localhost launch configuration."""
import gradio as gr

CSS = """
.gradio-container { max-width: 1180px !important; background:#faf9f6; }
.hero { background:linear-gradient(115deg,#075e66,#148786 65%,#ef9d65 140%);
 color:white; border-radius:24px; padding:32px; margin:12px 0 24px; }
.hero h1 { color:white; font-size:40px; margin:8px 0; }
.hero p { color:#efffff; } .kicker { letter-spacing:.16em; font-size:12px; }
.venue { padding:6px; } .venue h3 { font-size:24px; margin:8px 0; }
.venue-photo { width:100%; max-height:260px; object-fit:cover; border-radius:16px; }
.credit { font-size:12px; color:#526b6d; margin:5px 0 14px; }
.credit img { width:26px; height:26px; border-radius:50%; vertical-align:middle; }
.badge { display:inline-block; background:#e4f2eb; padding:6px 12px;
 border-radius:20px; color:#075e66; margin:4px 0; }
.venue a { color:#086b73; text-decoration:underline; }
"""


def launch_options(port=7860):
    return {"server_name": "127.0.0.1", "server_port": port,
            "share": False, "run_history": False, "show_error": False,
            "css": CSS, "theme": gr.themes.Soft(primary_hue="teal", secondary_hue="orange")}
