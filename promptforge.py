#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
╔══════════════════════════════════════════════════════════════════════════════╗
║          PROMPTFORGE v2.0 — INGEN Systems / DSI                            ║
║          Ultra-Powerful Prompt Engineering Studio                           ║
║          Architecture : JSON-driven, extensible, multi-technique           ║
╚══════════════════════════════════════════════════════════════════════════════╝
"""

import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import json
import os
import re
import time
import math
import datetime
import threading
from pathlib import Path
from typing import Optional

# ─── Chemins de configuration ───────────────────────────────────────────────
BASE_DIR = Path(__file__).parent
CONFIG_DIR = BASE_DIR / "configs"
EXPORT_DIR = BASE_DIR / "exports"
PRESETS_DIR = BASE_DIR / "presets"
HISTORY_FILE = BASE_DIR / "history.json"

for d in [EXPORT_DIR, PRESETS_DIR]:
    d.mkdir(exist_ok=True)


# ═══════════════════════════════════════════════════════════════════════════════
#  LOADER JSON — Charge et valide les configs
# ═══════════════════════════════════════════════════════════════════════════════
class ConfigLoader:
    """Charge toutes les configurations JSON de manière robuste."""

    def __init__(self, config_dir: Path):
        self.config_dir = config_dir
        self._cache: dict = {}

    def load(self, name: str) -> dict:
        """Charge un fichier JSON config avec mise en cache."""
        if name in self._cache:
            return self._cache[name]
        path = self.config_dir / f"{name}.json"
        if not path.exists():
            return {}
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        self._cache[name] = data
        return data

    def reload(self, name: str) -> dict:
        """Force le rechargement d'une config."""
        if name in self._cache:
            del self._cache[name]
        return self.load(name)

    def save_json(self, path: Path, data: dict):
        """Sauvegarde des données JSON."""
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)


# ═══════════════════════════════════════════════════════════════════════════════
#  PROMPT ENGINE — Cœur de la génération
# ═══════════════════════════════════════════════════════════════════════════════
class PromptEngine:
    """Moteur de construction de prompts par assemblage modulaire."""

    def __init__(self, loader: ConfigLoader):
        self.loader = loader

    def build(self,
              task: str,
              persona_id: Optional[str] = None,
              technique_id: Optional[str] = None,
              tone_id: Optional[str] = None,
              format_id: Optional[str] = None,
              constraint_ids: list = None,
              audience_id: Optional[str] = None,
              model_id: Optional[str] = None,
              template_id: Optional[str] = None,
              template_vars: dict = None,
              custom_context: str = "",
              few_shot_examples: str = "",
              chain_steps: int = 0) -> str:
        """Assemble un prompt complet depuis les modules configurés."""

        constraint_ids = constraint_ids or []
        template_vars = template_vars or {}
        parts = []

        # ── Données de config ──
        personas = self.loader.load("personas").get("personas", [])
        techniques = self.loader.load("techniques").get("techniques", [])
        modifiers = self.loader.load("modifiers")
        models_data = self.loader.load("models")
        templates_data = self.loader.load("templates").get("templates", [])

        # ── 1. MODÈLE : adapter le style de prompt ──
        model_style_note = ""
        if model_id:
            model_obj = next((m for m in models_data.get("models", []) if m["id"] == model_id), None)
            if model_obj:
                style_key = model_obj.get("prompt_style", "")
                style_desc = models_data.get("prompt_styles", {}).get(style_key, "")
                if style_desc:
                    model_style_note = f"[Format conseillé pour {model_obj['label']} : {style_desc}]\n\n"

        # ── 2. PERSONA / RÔLE SYSTÈME ──
        if persona_id:
            persona_obj = next((p for p in personas if p["id"] == persona_id), None)
            if persona_obj:
                parts.append(f"## RÔLE\n{persona_obj['system_prefix']}")
                if persona_obj.get("tone"):
                    parts.append(f"Ton adopté : {persona_obj['tone']}.")

        # ── 3. AUDIENCE ──
        if audience_id:
            audiences = modifiers.get("audiences", [])
            aud_obj = next((a for a in audiences if a["id"] == audience_id), None)
            if aud_obj:
                parts.append(f"\n## AUDIENCE\nCible cette réponse pour : {aud_obj['label']}.")

        # ── 4. CONTEXTE ADDITIONNEL ──
        if custom_context.strip():
            parts.append(f"\n## CONTEXTE\n{custom_context.strip()}")

        # ── 5. TEMPLATE (si sélectionné) ──
        if template_id:
            tmpl_obj = next((t for t in templates_data if t["id"] == template_id), None)
            if tmpl_obj:
                tmpl_text = tmpl_obj["template"]
                # Substitution des variables {var}
                for k, v in template_vars.items():
                    tmpl_text = tmpl_text.replace(f"{{{k}}}", v)
                parts.append(f"\n## TEMPLATE : {tmpl_obj['label']}\n{tmpl_text}")
                # Si un template est utilisé, la tâche est fusionnée dedans
                if task.strip() and "{tache}" not in tmpl_text:
                    parts.append(f"\n**Tâche additionnelle :** {task.strip()}")
                return self._finalize(parts, [], "", model_style_note)

        # ── 6. TECHNIQUE DE RAISONNEMENT ──
        technique_prefix = ""
        technique_suffix = ""
        if technique_id:
            tech_obj = next((t for t in techniques if t["id"] == technique_id), None)
            if tech_obj:
                technique_prefix = tech_obj.get("prefix", "")
                technique_suffix = tech_obj.get("suffix", "")
                parts.append(f"\n## TECHNIQUE : {tech_obj['label']}\n{tech_obj['description']}")

        # ── 7. FEW-SHOT EXAMPLES ──
        if few_shot_examples.strip():
            parts.append(f"\n## EXEMPLES\n{few_shot_examples.strip()}")

        # ── 8. TÂCHE PRINCIPALE ──
        full_task = f"{technique_prefix}{task.strip()}{technique_suffix}"
        if chain_steps > 0:
            steps_hint = "\n".join([f"   Étape {i+1} : ..." for i in range(chain_steps)])
            full_task += f"\n\nPlan en {chain_steps} étapes :\n{steps_hint}"
        parts.append(f"\n## TÂCHE\n{full_task}")

        # ── 9. TON ──
        modifier_parts = []
        if tone_id:
            tones = modifiers.get("tones", [])
            tone_obj = next((t for t in tones if t["id"] == tone_id), None)
            if tone_obj:
                modifier_parts.append(tone_obj["modifier"])

        # ── 10. FORMAT DE SORTIE ──
        if format_id and format_id != "prose":
            formats = modifiers.get("output_formats", [])
            fmt_obj = next((f for f in formats if f["id"] == format_id), None)
            if fmt_obj and fmt_obj.get("template"):
                modifier_parts.append(fmt_obj["template"])

        # ── 11. CONTRAINTES ──
        constraints = modifiers.get("constraints", [])
        active_constraints = []
        for cid in constraint_ids:
            c_obj = next((c for c in constraints if c["id"] == cid), None)
            if c_obj:
                active_constraints.append(f"• {c_obj['text']}")

        return self._finalize(parts, modifier_parts, "\n".join(active_constraints), model_style_note)

    def _finalize(self, parts, modifier_parts, constraints_text, model_note):
        """Assemble la sortie finale."""
        prompt = "\n".join(p for p in parts if p.strip())

        if modifier_parts or constraints_text:
            prompt += "\n\n## DIRECTIVES"
            for m in modifier_parts:
                prompt += f"\n• {m}"
            if constraints_text:
                prompt += f"\n{constraints_text}"

        if model_note:
            prompt = model_note + prompt

        return prompt.strip()

    def estimate_tokens(self, text: str) -> int:
        """Estimation rapide du nombre de tokens (approximation 4 chars/token)."""
        return max(1, len(text) // 4)

    def score_prompt(self, text: str) -> dict:
        """Évalue la qualité du prompt sur plusieurs dimensions."""
        score = {}
        text_lower = text.lower()

        # Clarté : présence d'une section tâche explicite
        score["clarté"] = min(10, 4 + (2 if "##" in text else 0) +
                              (2 if "tâche" in text_lower or "task" in text_lower else 0) +
                              (2 if len(text) > 200 else 0))

        # Technique : usage d'une méthode de raisonnement
        reasoning_kw = ["étape", "step", "raisonne", "analyse", "chain", "tree", "cot", "réfléchi"]
        score["technique"] = min(10, 3 + sum(2 for kw in reasoning_kw if kw in text_lower))

        # Contexte : richesse du contexte fourni
        score["contexte"] = min(10, 2 + (3 if len(text) > 400 else 1) +
                                (2 if "contexte" in text_lower or "context" in text_lower else 0) +
                                (3 if "exemple" in text_lower or "example" in text_lower else 0))

        # Format : structure de sortie définie
        format_kw = ["format", "json", "xml", "markdown", "tableau", "bullet", "liste", "rapport"]
        score["format"] = min(10, 2 + sum(2 for kw in format_kw if kw in text_lower))

        # Contraintes : présence de garde-fous
        constraint_kw = ["évite", "ne pas", "uniquement", "limit", "contraint", "règle", "always", "never"]
        score["contraintes"] = min(10, 2 + sum(2 for kw in constraint_kw if kw in text_lower))

        score["total"] = round(sum(score.values()) / (len(score) - 1) if len(score) > 1 else 0, 1)
        return score


# ═══════════════════════════════════════════════════════════════════════════════
#  HISTORY MANAGER
# ═══════════════════════════════════════════════════════════════════════════════
class HistoryManager:
    def __init__(self, path: Path, max_entries: int = 100):
        self.path = path
        self.max_entries = max_entries
        self.entries: list = self._load()

    def _load(self) -> list:
        if self.path.exists():
            with open(self.path, "r", encoding="utf-8") as f:
                return json.load(f)
        return []

    def add(self, prompt: str, meta: dict = None):
        entry = {
            "timestamp": datetime.datetime.now().isoformat(),
            "prompt": prompt,
            "tokens": len(prompt) // 4,
            "meta": meta or {}
        }
        self.entries.insert(0, entry)
        if len(self.entries) > self.max_entries:
            self.entries = self.entries[:self.max_entries]
        self._save()

    def _save(self):
        with open(self.path, "w", encoding="utf-8") as f:
            json.dump(self.entries, f, indent=2, ensure_ascii=False)

    def search(self, query: str) -> list:
        q = query.lower()
        return [e for e in self.entries if q in e["prompt"].lower()]


# ═══════════════════════════════════════════════════════════════════════════════
#  INTERFACE PRINCIPALE — PromptForge
# ═══════════════════════════════════════════════════════════════════════════════
class PromptForge(tk.Tk):

    def __init__(self):
        super().__init__()

        # Charger settings en premier
        self.loader = ConfigLoader(CONFIG_DIR)
        self.settings = self.loader.load("settings")
        self.colors = self.settings.get("ui", {}).get("colors", {})
        self.engine = PromptEngine(self.loader)
        self.history = HistoryManager(HISTORY_FILE)

        self._setup_window()
        self._apply_style()
        self._build_ui()
        self._bind_shortcuts()
        self._refresh_all_combos()
        self._animate_title()

    def _setup_window(self):
        cfg = self.settings.get("ui", {})
        self.title("▓▒░ PROMPTFORGE v2.0 — INGEN Systems ░▒▓")
        self.geometry(f"{cfg.get('window_width', 1400)}x{cfg.get('window_height', 900)}")
        self.configure(bg=self.colors.get("bg_dark", "#0a0f0a"))
        self.minsize(1100, 700)

    def _c(self, key: str, fallback: str = "#00ff41") -> str:
        return self.colors.get(key, fallback)

    def _apply_style(self):
        """Configure le style ttk global (thème phosphore)."""
        style = ttk.Style(self)
        style.theme_use("clam")
        c = self._c

        # Notebook (onglets)
        style.configure("TNotebook",
                         background=c("bg_dark"),
                         borderwidth=0)
        style.configure("TNotebook.Tab",
                         background=c("bg_panel"),
                         foreground=c("text_secondary"),
                         padding=[12, 4],
                         font=("Courier New", 10, "bold"))
        style.map("TNotebook.Tab",
                  background=[("selected", c("accent_dim")), ("active", c("bg_hover"))],
                  foreground=[("selected", c("accent_primary")), ("active", c("text_primary"))])

        # Combobox
        style.configure("TCombobox",
                         fieldbackground=c("bg_input"),
                         background=c("bg_panel"),
                         foreground=c("text_primary"),
                         selectbackground=c("accent_dim"),
                         selectforeground=c("accent_primary"),
                         arrowcolor=c("accent_primary"),
                         bordercolor=c("border_color"),
                         font=("Courier New", 10))
        style.map("TCombobox", fieldbackground=[("readonly", c("bg_input"))])

        # Checkbutton
        style.configure("Green.TCheckbutton",
                         background=c("bg_panel"),
                         foreground=c("text_primary"),
                         font=("Courier New", 10))
        style.map("Green.TCheckbutton",
                  foreground=[("active", c("accent_primary"))],
                  background=[("active", c("bg_hover"))])

        # Scrollbar
        style.configure("Vertical.TScrollbar",
                         background=c("scrollbar_bg"),
                         troughcolor=c("bg_dark"),
                         arrowcolor=c("accent_primary"),
                         bordercolor=c("border_color"))

        # LabelFrame
        style.configure("Phosphor.TLabelframe",
                         background=c("bg_panel"),
                         foreground=c("accent_primary"),
                         bordercolor=c("border_color"))
        style.configure("Phosphor.TLabelframe.Label",
                         background=c("bg_panel"),
                         foreground=c("accent_primary"),
                         font=("Courier New", 10, "bold"))

    # ─── Raccourcis clavier ─────────────────────────────────────────────────
    def _bind_shortcuts(self):
        self.bind("<Control-Return>", lambda e: self._generate())
        self.bind("<Control-Shift-C>", lambda e: self._copy_prompt())
        self.bind("<Control-l>", lambda e: self._clear_all())
        self.bind("<Control-s>", lambda e: self._save_preset())
        self.bind("<Control-e>", lambda e: self._export())
        self.bind("<Control-h>", lambda e: self._show_history())

    # ─── Animation titre ASCII ──────────────────────────────────────────────
    def _animate_title(self):
        frames = [
            "▓▒░ PROMPTFORGE v2.0 — INGEN Systems ░▒▓",
            "▒░▓ PROMPTFORGE v2.0 — INGEN Systems ▓░▒",
            "░▒▓ PROMPTFORGE v2.0 — INGEN Systems ▓▒░",
        ]
        self._title_frame = 0

        def _tick():
            self.title(frames[self._title_frame % len(frames)])
            self._title_frame += 1
            self.after(1200, _tick)

        self.after(2000, _tick)

    # ═══════════════════════════════════════════════════════════════════════
    #  CONSTRUCTION UI
    # ═══════════════════════════════════════════════════════════════════════
    def _build_ui(self):
        c = self._c

        # Header
        self._build_header()

        # Zone principale
        main = tk.Frame(self, bg=c("bg_dark"))
        main.pack(fill="both", expand=True, padx=8, pady=(0, 8))

        # Panneau gauche (contrôles) + droit (sortie)
        left = tk.Frame(main, bg=c("bg_dark"), width=560)
        left.pack(side="left", fill="y", padx=(0, 6))
        left.pack_propagate(False)

        right = tk.Frame(main, bg=c("bg_dark"))
        right.pack(side="left", fill="both", expand=True)

        self._build_controls(left)
        self._build_output(right)

        # Barre de statut
        self._build_statusbar()

    def _build_header(self):
        c = self._c
        hdr = tk.Frame(self, bg=c("bg_panel"), height=64)
        hdr.pack(fill="x", padx=0, pady=0)
        hdr.pack_propagate(False)

        # Logo ASCII
        logo_lines = [
            "╔═══╗ ╦═╗╔═╗╔╦╗╔═╗╔╦╗╔═╗╔═╗╦═╗╔═╗╔═╗",
            "╠═══╝ ╠╦╝║ ║║║║╠═╝ ║ ╠╣ ║ ║╠╦╝║ ╦║╣ ",
            "╚═══╝ ╩╚═╚═╝╩ ╩╩   ╩ ╚  ╚═╝╩╚═╚═╝╚═╝",
        ]
        for i, line in enumerate(logo_lines):
            lbl = tk.Label(hdr, text=line, font=("Courier New", 8, "bold"),
                           fg=c("accent_secondary") if i == 1 else c("text_secondary"),
                           bg=c("bg_panel"))
            lbl.place(x=10, y=4 + i * 18)

        # Info droite
        info = tk.Label(hdr,
                        text="[ INGEN Systems / DSI ]  ·  Ultra Prompt Engineering Studio  ·  v2.0",
                        font=("Courier New", 9), fg=c("text_muted"), bg=c("bg_panel"))
        info.pack(side="right", padx=16, pady=8)

        # Séparateur
        sep = tk.Frame(self, bg=c("accent_dim"), height=2)
        sep.pack(fill="x")

    def _build_controls(self, parent):
        """Panneau gauche : tous les contrôles de génération."""
        c = self._c

        # Canvas scrollable pour les contrôles
        outer = tk.Frame(parent, bg=c("bg_dark"))
        outer.pack(fill="both", expand=True)

        canvas = tk.Canvas(outer, bg=c("bg_dark"), highlightthickness=0, borderwidth=0)
        vsb = ttk.Scrollbar(outer, orient="vertical", command=canvas.yview)
        canvas.configure(yscrollcommand=vsb.set)

        vsb.pack(side="right", fill="y")
        canvas.pack(side="left", fill="both", expand=True)

        inner = tk.Frame(canvas, bg=c("bg_dark"))
        win_id = canvas.create_window((0, 0), window=inner, anchor="nw")

        def _on_configure(e):
            canvas.configure(scrollregion=canvas.bbox("all"))
            canvas.itemconfig(win_id, width=canvas.winfo_width())

        inner.bind("<Configure>", _on_configure)
        canvas.bind("<Configure>", lambda e: canvas.itemconfig(win_id, width=e.width))
        canvas.bind_all("<MouseWheel>", lambda e: canvas.yview_scroll(-1 * (e.delta // 120), "units"))

        # ── Onglets de contrôle ──
        notebook = ttk.Notebook(inner)
        notebook.pack(fill="both", expand=True, padx=4, pady=4)

        # Onglet 1 : Construction
        tab_build = tk.Frame(notebook, bg=c("bg_dark"))
        notebook.add(tab_build, text=" ⚙ CONSTRUCTION ")

        # Onglet 2 : Template
        tab_tmpl = tk.Frame(notebook, bg=c("bg_dark"))
        notebook.add(tab_tmpl, text=" 📋 TEMPLATES ")

        # Onglet 3 : Avancé
        tab_adv = tk.Frame(notebook, bg=c("bg_dark"))
        notebook.add(tab_adv, text=" 🔬 AVANCÉ ")

        # Onglet 4 : Bibliothèque
        tab_lib = tk.Frame(notebook, bg=c("bg_dark"))
        notebook.add(tab_lib, text=" 📚 PRESETS ")

        self._build_tab_construction(tab_build)
        self._build_tab_templates(tab_tmpl)
        self._build_tab_advanced(tab_adv)
        self._build_tab_presets(tab_lib)

        # ── Boutons d'action ──
        self._build_action_buttons(parent)

    def _section_label(self, parent, text: str):
        c = self._c
        frm = tk.Frame(parent, bg=self._c("bg_dark"))
        frm.pack(fill="x", pady=(10, 2))
        tk.Label(frm, text=f"┌─ {text} ", font=("Courier New", 9, "bold"),
                 fg=self._c("accent_primary"), bg=self._c("bg_dark")).pack(side="left")
        tk.Frame(frm, bg=self._c("border_color"), height=1).pack(side="left", fill="x", expand=True, pady=6)

    def _combo(self, parent, var, values_dict: dict, **kwargs) -> ttk.Combobox:
        """Combobox avec valeurs label→id."""
        labels = list(values_dict.keys())
        combo = ttk.Combobox(parent, textvariable=var, values=labels,
                             state="readonly", font=("Courier New", 10), **kwargs)
        return combo

    def _build_tab_construction(self, parent):
        c = self._c
        pad = {"padx": 8, "pady": 3}

        # Tâche principale
        self._section_label(parent, "TÂCHE PRINCIPALE")
        self.task_text = tk.Text(parent, height=5, font=("Courier New", 10),
                                 bg=c("bg_input"), fg=c("text_primary"),
                                 insertbackground=c("accent_primary"),
                                 selectbackground=c("accent_dim"),
                                 relief="flat", wrap="word", padx=6, pady=6)
        self.task_text.pack(fill="x", **pad)
        self.task_text.bind("<KeyRelease>", self._on_task_change)

        # Persona
        self._section_label(parent, "PERSONA / RÔLE")
        self.persona_var = tk.StringVar(value="— Aucun —")
        self.persona_combo = ttk.Combobox(parent, textvariable=self.persona_var,
                                          state="readonly", font=("Courier New", 10))
        self.persona_combo.pack(fill="x", **pad)
        self.persona_combo.bind("<<ComboboxSelected>>", self._on_persona_change)

        self.persona_desc = tk.Label(parent, text="", font=("Courier New", 8),
                                     fg=c("text_muted"), bg=c("bg_dark"),
                                     wraplength=480, justify="left")
        self.persona_desc.pack(fill="x", padx=10, pady=(0, 4))

        # Technique
        self._section_label(parent, "TECHNIQUE DE RAISONNEMENT")
        self.technique_var = tk.StringVar(value="— Aucune —")
        self.technique_combo = ttk.Combobox(parent, textvariable=self.technique_var,
                                            state="readonly", font=("Courier New", 10))
        self.technique_combo.pack(fill="x", **pad)
        self.technique_combo.bind("<<ComboboxSelected>>", self._on_technique_change)

        self.technique_desc = tk.Label(parent, text="", font=("Courier New", 8),
                                       fg=c("text_muted"), bg=c("bg_dark"),
                                       wraplength=480, justify="left")
        self.technique_desc.pack(fill="x", padx=10, pady=(0, 4))

        # Modèle cible
        self._section_label(parent, "MODÈLE LLM CIBLE")
        self.model_var = tk.StringVar(value="— Générique —")
        self.model_combo = ttk.Combobox(parent, textvariable=self.model_var,
                                        state="readonly", font=("Courier New", 10))
        self.model_combo.pack(fill="x", **pad)
        self.model_combo.bind("<<ComboboxSelected>>", self._on_model_change)

        self.model_info = tk.Label(parent, text="", font=("Courier New", 8),
                                   fg=c("accent_info"), bg=c("bg_dark"),
                                   wraplength=480, justify="left")
        self.model_info.pack(fill="x", padx=10, pady=(0, 4))

        # Ton + Format (côte à côte)
        self._section_label(parent, "TON & FORMAT DE SORTIE")
        row_tf = tk.Frame(parent, bg=c("bg_dark"))
        row_tf.pack(fill="x", **pad)

        tk.Label(row_tf, text="Ton :", font=("Courier New", 9),
                 fg=c("text_secondary"), bg=c("bg_dark")).pack(side="left")
        self.tone_var = tk.StringVar(value="— Neutre —")
        self.tone_combo = ttk.Combobox(row_tf, textvariable=self.tone_var,
                                       state="readonly", font=("Courier New", 10), width=20)
        self.tone_combo.pack(side="left", padx=(4, 12))

        tk.Label(row_tf, text="Format :", font=("Courier New", 9),
                 fg=c("text_secondary"), bg=c("bg_dark")).pack(side="left")
        self.format_var = tk.StringVar(value="Prose libre")
        self.format_combo = ttk.Combobox(row_tf, textvariable=self.format_var,
                                         state="readonly", font=("Courier New", 10), width=20)
        self.format_combo.pack(side="left", padx=4)

        # Audience
        self._section_label(parent, "AUDIENCE CIBLE")
        self.audience_var = tk.StringVar(value="— Non spécifiée —")
        self.audience_combo = ttk.Combobox(parent, textvariable=self.audience_var,
                                           state="readonly", font=("Courier New", 10))
        self.audience_combo.pack(fill="x", **pad)

        # Contraintes (checkboxes)
        self._section_label(parent, "CONTRAINTES ACTIVES")
        self.constraint_vars = {}
        mod_data = self.loader.load("modifiers")
        constraints = mod_data.get("constraints", [])
        cf = tk.Frame(parent, bg=c("bg_dark"))
        cf.pack(fill="x", padx=8)
        for i, cstr in enumerate(constraints):
            var = tk.BooleanVar(value=False)
            self.constraint_vars[cstr["id"]] = var
            col = i % 2
            row_n = i // 2
            cb = ttk.Checkbutton(cf, text=f"◈ {cstr['label']}", variable=var,
                                 style="Green.TCheckbutton",
                                 command=self._on_option_change)
            cb.grid(row=row_n, column=col, sticky="w", padx=4, pady=1)

    def _build_tab_templates(self, parent):
        c = self._c
        pad = {"padx": 8, "pady": 4}

        self._section_label(parent, "TEMPLATE PRÉDÉFINI")
        tk.Label(parent, text="Sélectionne un template métier et remplis les variables automatiquement.",
                 font=("Courier New", 8), fg=c("text_muted"), bg=c("bg_dark"), wraplength=490).pack(padx=8)

        self.template_var = tk.StringVar(value="— Aucun —")
        self.template_combo = ttk.Combobox(parent, textvariable=self.template_var,
                                           state="readonly", font=("Courier New", 10))
        self.template_combo.pack(fill="x", **pad)
        self.template_combo.bind("<<ComboboxSelected>>", self._on_template_change)

        self.template_desc_lbl = tk.Label(parent, text="", font=("Courier New", 8),
                                          fg=c("accent_warn"), bg=c("bg_dark"),
                                          wraplength=490, justify="left")
        self.template_desc_lbl.pack(fill="x", padx=10, pady=(0, 6))

        # Variables du template
        self._section_label(parent, "VARIABLES DU TEMPLATE")
        self.template_vars_frame = tk.Frame(parent, bg=c("bg_dark"))
        self.template_vars_frame.pack(fill="x", padx=8, pady=4)
        self._template_var_widgets = {}

    def _build_tab_advanced(self, parent):
        c = self._c
        pad = {"padx": 8, "pady": 4}

        # Contexte additionnel
        self._section_label(parent, "CONTEXTE ADDITIONNEL")
        tk.Label(parent, text="Informations de fond, contraintes métier, lore, données de référence...",
                 font=("Courier New", 8), fg=c("text_muted"), bg=c("bg_dark")).pack(padx=8)
        self.context_text = tk.Text(parent, height=5, font=("Courier New", 10),
                                    bg=c("bg_input"), fg=c("text_primary"),
                                    insertbackground=c("accent_primary"),
                                    selectbackground=c("accent_dim"),
                                    relief="flat", wrap="word", padx=6, pady=6)
        self.context_text.pack(fill="x", **pad)

        # Few-shot examples
        self._section_label(parent, "EXEMPLES FEW-SHOT")
        tk.Label(parent, text="Format : Input: ... → Output: ... (une paire par ligne)",
                 font=("Courier New", 8), fg=c("text_muted"), bg=c("bg_dark")).pack(padx=8)
        self.fewshot_text = tk.Text(parent, height=5, font=("Courier New", 10),
                                    bg=c("bg_input"), fg=c("text_primary"),
                                    insertbackground=c("accent_primary"),
                                    selectbackground=c("accent_dim"),
                                    relief="flat", wrap="word", padx=6, pady=6)
        self.fewshot_text.pack(fill="x", **pad)

        # Chain steps
        self._section_label(parent, "CHAIN-OF-THOUGHT — ÉTAPES")
        row = tk.Frame(parent, bg=c("bg_dark"))
        row.pack(fill="x", **pad)
        tk.Label(row, text="Nombre d'étapes guidées (0 = désactivé) :", font=("Courier New", 9),
                 fg=c("text_secondary"), bg=c("bg_dark")).pack(side="left")
        self.chain_steps_var = tk.IntVar(value=0)
        spin = tk.Spinbox(row, from_=0, to=10, textvariable=self.chain_steps_var,
                          font=("Courier New", 10), width=4,
                          bg=c("bg_input"), fg=c("text_primary"),
                          buttonbackground=c("bg_panel"),
                          insertbackground=c("accent_primary"),
                          relief="flat")
        spin.pack(side="left", padx=8)

        # Snippet / notes custom
        self._section_label(parent, "SNIPPET LIBRE (ajouté en fin de prompt)")
        self.snippet_text = tk.Text(parent, height=4, font=("Courier New", 10),
                                    bg=c("bg_input"), fg=c("text_primary"),
                                    insertbackground=c("accent_primary"),
                                    selectbackground=c("accent_dim"),
                                    relief="flat", wrap="word", padx=6, pady=6)
        self.snippet_text.pack(fill="x", **pad)

    def _build_tab_presets(self, parent):
        c = self._c
        pad = {"padx": 8, "pady": 4}

        self._section_label(parent, "PRESETS SAUVEGARDÉS")
        tk.Label(parent, text="Charge ou sauvegarde une configuration complète.",
                 font=("Courier New", 8), fg=c("text_muted"), bg=c("bg_dark")).pack(padx=8)

        # Liste des presets
        self.preset_listbox = tk.Listbox(parent, height=10,
                                         font=("Courier New", 10),
                                         bg=c("bg_input"), fg=c("text_primary"),
                                         selectbackground=c("accent_dim"),
                                         selectforeground=c("accent_secondary"),
                                         relief="flat", borderwidth=0,
                                         activestyle="none")
        self.preset_listbox.pack(fill="x", **pad)

        btns = tk.Frame(parent, bg=c("bg_dark"))
        btns.pack(fill="x", **pad)
        for txt, cmd in [("▶ CHARGER", self._load_preset),
                          ("✦ SAUVER", self._save_preset),
                          ("✕ SUPPRIMER", self._delete_preset)]:
            tk.Button(btns, text=txt, command=cmd,
                      font=("Courier New", 9, "bold"),
                      bg=c("bg_panel"), fg=c("text_primary"),
                      activebackground=c("bg_hover"), activeforeground=c("accent_primary"),
                      relief="flat", padx=8).pack(side="left", padx=2)

        self._refresh_preset_list()

    def _build_action_buttons(self, parent):
        c = self._c
        frm = tk.Frame(parent, bg=c("bg_panel"), pady=6)
        frm.pack(fill="x", side="bottom")

        sep = tk.Frame(frm, bg=c("accent_dim"), height=1)
        sep.pack(fill="x", pady=(0, 6))

        btn_cfg = [
            ("⚡ GÉNÉRER  [Ctrl+↵]", self._generate, "accent_primary", "bg_dark"),
            ("⎘ COPIER  [Ctrl+⇧C]", self._copy_prompt, "accent_secondary", "bg_panel"),
            ("↓ EXPORTER  [Ctrl+E]", self._export, "accent_warn", "bg_panel"),
            ("⌫ EFFACER  [Ctrl+L]", self._clear_all, "accent_error", "bg_panel"),
        ]
        for txt, cmd, fg_key, bg_key in btn_cfg:
            tk.Button(frm, text=txt, command=cmd,
                      font=("Courier New", 10, "bold"),
                      bg=c(bg_key), fg=c(fg_key),
                      activebackground=c("bg_hover"), activeforeground=c(fg_key),
                      relief="flat", padx=10, pady=6).pack(side="left", padx=4, pady=2)

        # Bouton historique
        tk.Button(frm, text="◷ HISTORIQUE  [Ctrl+H]", command=self._show_history,
                  font=("Courier New", 10, "bold"),
                  bg=c("bg_panel"), fg=c("accent_info"),
                  activebackground=c("bg_hover"), activeforeground=c("accent_info"),
                  relief="flat", padx=10, pady=6).pack(side="right", padx=4, pady=2)

    def _build_output(self, parent):
        c = self._c

        # Header sortie
        hdr = tk.Frame(parent, bg=c("bg_panel"), pady=4)
        hdr.pack(fill="x")
        tk.Label(hdr, text="◈ PROMPT GÉNÉRÉ", font=("Courier New", 11, "bold"),
                 fg=c("accent_primary"), bg=c("bg_panel")).pack(side="left", padx=10)

        # Score panel
        self.score_frame = tk.Frame(hdr, bg=c("bg_panel"))
        self.score_frame.pack(side="right", padx=10)
        self.score_labels = {}
        for dim in ["clarté", "technique", "contexte", "format", "contraintes"]:
            lbl = tk.Label(self.score_frame, text=f"{dim[:3].upper()}:—",
                           font=("Courier New", 8, "bold"),
                           fg=c("text_muted"), bg=c("bg_panel"))
            lbl.pack(side="left", padx=3)
            self.score_labels[dim] = lbl

        self.total_score_lbl = tk.Label(hdr, text="▣ —/10",
                                         font=("Courier New", 11, "bold"),
                                         fg=c("text_muted"), bg=c("bg_panel"))
        self.total_score_lbl.pack(side="right", padx=6)

        sep = tk.Frame(parent, bg=c("border_color"), height=1)
        sep.pack(fill="x")

        # Zone de texte de sortie
        out_frame = tk.Frame(parent, bg=c("bg_dark"))
        out_frame.pack(fill="both", expand=True, padx=0, pady=0)

        self.output_text = tk.Text(out_frame,
                                   font=("Courier New", 11),
                                   bg=c("bg_input"), fg=c("accent_primary"),
                                   insertbackground=c("accent_secondary"),
                                   selectbackground=c("accent_dim"),
                                   selectforeground=c("accent_secondary"),
                                   relief="flat", wrap="word",
                                   padx=14, pady=12,
                                   spacing1=2, spacing2=2)
        vsb = ttk.Scrollbar(out_frame, orient="vertical", command=self.output_text.yview)
        self.output_text.configure(yscrollcommand=vsb.set)
        vsb.pack(side="right", fill="y")
        self.output_text.pack(side="left", fill="both", expand=True)

        # Configuration des tags de couleur pour le texte de sortie
        self.output_text.tag_configure("header", foreground=c("accent_secondary"),
                                        font=("Courier New", 11, "bold"))
        self.output_text.tag_configure("section", foreground=c("accent_warn"),
                                        font=("Courier New", 10, "bold"))
        self.output_text.tag_configure("code", foreground=c("accent_info"),
                                        font=("Courier New", 10))
        self.output_text.tag_configure("muted", foreground=c("text_muted"))

        # Barre inférieure (tokens, etc.)
        info_bar = tk.Frame(parent, bg=c("bg_panel"), pady=3)
        info_bar.pack(fill="x", side="bottom")
        self.token_lbl = tk.Label(info_bar, text="TOKENS: 0  |  CHARS: 0",
                                   font=("Courier New", 9),
                                   fg=c("text_secondary"), bg=c("bg_panel"))
        self.token_lbl.pack(side="left", padx=10)
        self.time_lbl = tk.Label(info_bar, text="",
                                  font=("Courier New", 9),
                                  fg=c("text_muted"), bg=c("bg_panel"))
        self.time_lbl.pack(side="right", padx=10)

    def _build_statusbar(self):
        c = self._c
        bar = tk.Frame(self, bg=c("bg_panel"), height=22)
        bar.pack(fill="x", side="bottom")
        self.status_var = tk.StringVar(value="◉ PRÊT  —  INGEN Systems PromptForge v2.0")
        tk.Label(bar, textvariable=self.status_var,
                 font=("Courier New", 8), fg=c("text_secondary"), bg=c("bg_panel"),
                 anchor="w").pack(side="left", padx=8)
        tk.Label(bar, text=f"◷ {datetime.datetime.now().strftime('%Y-%m-%d')}",
                 font=("Courier New", 8), fg=c("text_muted"), bg=c("bg_panel")).pack(side="right", padx=8)

    # ═══════════════════════════════════════════════════════════════════════
    #  REFRESH — Peuple les combos depuis les JSONs
    # ═══════════════════════════════════════════════════════════════════════
    def _refresh_all_combos(self):
        # Personas
        personas = self.loader.load("personas").get("personas", [])
        self._personas_map = {"— Aucun —": None}
        for p in personas:
            label = f"{p['icon']} {p['label']}"
            self._personas_map[label] = p
        self.persona_combo["values"] = list(self._personas_map.keys())

        # Techniques
        techniques = self.loader.load("techniques").get("techniques", [])
        self._techniques_map = {"— Aucune —": None}
        for t in techniques:
            self._techniques_map[t["label"]] = t
        self.technique_combo["values"] = list(self._techniques_map.keys())

        # Modèles
        models = self.loader.load("models").get("models", [])
        self._models_map = {"— Générique —": None}
        for m in models:
            lbl = f"[{m['provider']}] {m['label']}"
            self._models_map[lbl] = m
        self.model_combo["values"] = list(self._models_map.keys())

        # Modifiers
        mod = self.loader.load("modifiers")
        
        # Tons
        self._tones_map = {"— Neutre —": None}
        for t in mod.get("tones", []):
            self._tones_map[t["label"]] = t
        self.tone_combo["values"] = list(self._tones_map.keys())

        # Formats
        self._formats_map = {"Prose libre": None}
        for f in mod.get("output_formats", []):
            self._formats_map[f["label"]] = f
        self.format_combo["values"] = list(self._formats_map.keys())

        # Audiences
        self._audiences_map = {"— Non spécifiée —": None}
        for a in mod.get("audiences", []):
            self._audiences_map[a["label"]] = a
        self.audience_combo["values"] = list(self._audiences_map.keys())

        # Templates
        templates = self.loader.load("templates").get("templates", [])
        self._templates_map = {"— Aucun —": None}
        for t in templates:
            self._templates_map[f"{t['icon']} {t['label']}"] = t
        self.template_combo["values"] = list(self._templates_map.keys())

    # ═══════════════════════════════════════════════════════════════════════
    #  ÉVÉNEMENTS
    # ═══════════════════════════════════════════════════════════════════════
    def _on_persona_change(self, event=None):
        p = self._personas_map.get(self.persona_var.get())
        if p:
            self.persona_desc.config(text=f"◦ {p['system_prefix'][:120]}...")
        else:
            self.persona_desc.config(text="")

    def _on_technique_change(self, event=None):
        t = self._techniques_map.get(self.technique_var.get())
        if t:
            self.technique_desc.config(text=f"◦ {t['description']}  [Tags: {', '.join(t.get('tags', []))}]")
        else:
            self.technique_desc.config(text="")

    def _on_model_change(self, event=None):
        m = self._models_map.get(self.model_var.get())
        if m:
            strengths = ", ".join(m.get("strengths", []))
            ctx = m.get("context_window", 0)
            self.model_info.config(
                text=f"◦ Contexte: {ctx:,} tokens | Forces: {strengths}\n◦ {m.get('special_notes', '')}"
            )
        else:
            self.model_info.config(text="")

    def _on_template_change(self, event=None):
        t = self._templates_map.get(self.template_var.get())
        # Nettoyer les widgets de variables précédents
        for w in self.template_vars_frame.winfo_children():
            w.destroy()
        self._template_var_widgets.clear()

        if not t:
            self.template_desc_lbl.config(text="")
            return

        self.template_desc_lbl.config(text=f"◦ {t['description']}")

        c = self._c
        for var_name in t.get("variables", []):
            row = tk.Frame(self.template_vars_frame, bg=c("bg_dark"))
            row.pack(fill="x", pady=2)
            tk.Label(row, text=f"{var_name} :", font=("Courier New", 9, "bold"),
                     fg=c("accent_warn"), bg=c("bg_dark"), width=18, anchor="w").pack(side="left")
            entry_var = tk.StringVar()
            entry = tk.Entry(row, textvariable=entry_var,
                             font=("Courier New", 10),
                             bg=c("bg_input"), fg=c("text_primary"),
                             insertbackground=c("accent_primary"),
                             relief="flat")
            entry.pack(side="left", fill="x", expand=True, padx=4)
            self._template_var_widgets[var_name] = entry_var

    def _on_task_change(self, event=None):
        """Mise à jour live du compteur de tokens."""
        txt = self.task_text.get("1.0", "end-1c")
        n = len(txt)
        t = n // 4
        self.token_lbl.config(text=f"TASK TOKENS: ~{t}  |  CHARS: {n}")

    def _on_option_change(self, event=None):
        pass  # Hook pour futures extensions

    # ═══════════════════════════════════════════════════════════════════════
    #  GÉNÉRATION
    # ═══════════════════════════════════════════════════════════════════════
    def _generate(self, event=None):
        t0 = time.time()
        self._set_status("⚡ Génération en cours...")

        task = self.task_text.get("1.0", "end-1c").strip()
        if not task and self.template_var.get() == "— Aucun —":
            messagebox.showwarning("PromptForge", "Entrez une tâche ou sélectionnez un template.")
            return

        # Récupérer les IDs sélectionnés
        persona_id = None
        p = self._personas_map.get(self.persona_var.get())
        if p:
            persona_id = p["id"]

        technique_id = None
        t = self._techniques_map.get(self.technique_var.get())
        if t:
            technique_id = t["id"]

        model_id = None
        m = self._models_map.get(self.model_var.get())
        if m:
            model_id = m["id"]

        tone_id = None
        tn = getattr(self, "_tones_map", {}).get(self.tone_var.get())
        if tn:
            tone_id = tn["id"]

        format_id = None
        fmt = getattr(self, "_formats_map", {}).get(self.format_var.get())
        if fmt:
            format_id = fmt["id"]

        audience_id = None
        aud = getattr(self, "_audiences_map", {}).get(self.audience_var.get())
        if aud:
            audience_id = aud["id"]

        template_id = None
        tmpl = getattr(self, "_templates_map", {}).get(self.template_var.get())
        if tmpl:
            template_id = tmpl["id"]

        constraint_ids = [cid for cid, var in self.constraint_vars.items() if var.get()]

        template_vars = {k: v.get() for k, v in self._template_var_widgets.items()}
        custom_context = self.context_text.get("1.0", "end-1c")
        few_shot = self.fewshot_text.get("1.0", "end-1c")
        chain_steps = self.chain_steps_var.get()
        snippet = self.snippet_text.get("1.0", "end-1c").strip()

        # Génération
        prompt = self.engine.build(
            task=task,
            persona_id=persona_id,
            technique_id=technique_id,
            tone_id=tone_id,
            format_id=format_id,
            constraint_ids=constraint_ids,
            audience_id=audience_id,
            model_id=model_id,
            template_id=template_id,
            template_vars=template_vars,
            custom_context=custom_context,
            few_shot_examples=few_shot,
            chain_steps=chain_steps
        )

        # Ajouter snippet custom
        if snippet:
            prompt += f"\n\n---\n{snippet}"

        # Afficher
        self._display_prompt(prompt)

        # Scorer
        score = self.engine.score_prompt(prompt)
        self._update_score(score)

        # Tokens
        n_tok = self.engine.estimate_tokens(prompt)
        self.token_lbl.config(text=f"TOKENS: ~{n_tok}  |  CHARS: {len(prompt)}")

        # Historique
        self.history.add(prompt, meta={
            "persona": persona_id, "technique": technique_id,
            "model": model_id, "tone": tone_id
        })

        elapsed = time.time() - t0
        self.time_lbl.config(text=f"⏱ {elapsed:.3f}s")
        self._set_status(f"◉ Prompt généré — {n_tok} tokens estimés — Score global : {score['total']}/10")

    def _display_prompt(self, prompt: str):
        c = self._c
        self.output_text.config(state="normal")
        self.output_text.delete("1.0", "end")

        # Colorisation syntaxique basique
        for line in prompt.split("\n"):
            if line.startswith("## "):
                self.output_text.insert("end", line + "\n", "header")
            elif line.startswith("• ") or line.startswith("◦ ") or line.startswith("◈ "):
                self.output_text.insert("end", line + "\n", "section")
            elif line.startswith("```"):
                self.output_text.insert("end", line + "\n", "code")
            elif line.startswith("[") and line.endswith("]"):
                self.output_text.insert("end", line + "\n", "muted")
            else:
                self.output_text.insert("end", line + "\n")

        self.output_text.config(state="disabled")
        self._current_prompt = prompt

    def _update_score(self, score: dict):
        c = self._c
        for dim, lbl in self.score_labels.items():
            v = score.get(dim, 0)
            color = c("accent_primary") if v >= 7 else (c("accent_warn") if v >= 4 else c("accent_error"))
            lbl.config(text=f"{dim[:3].upper()}:{v}", fg=color)

        total = score.get("total", 0)
        color = c("accent_primary") if total >= 7 else (c("accent_warn") if total >= 4 else c("accent_error"))
        bar = "█" * int(total) + "░" * (10 - int(total))
        self.total_score_lbl.config(text=f"▣ {total}/10 [{bar}]", fg=color)

    # ═══════════════════════════════════════════════════════════════════════
    #  ACTIONS
    # ═══════════════════════════════════════════════════════════════════════
    def _copy_prompt(self):
        prompt = getattr(self, "_current_prompt", "")
        if not prompt:
            return
        self.clipboard_clear()
        self.clipboard_append(prompt)
        self._set_status("◉ Prompt copié dans le presse-papiers.")

    def _clear_all(self):
        self.task_text.delete("1.0", "end")
        self.context_text.delete("1.0", "end")
        self.fewshot_text.delete("1.0", "end")
        self.snippet_text.delete("1.0", "end")
        self.output_text.config(state="normal")
        self.output_text.delete("1.0", "end")
        self.output_text.config(state="disabled")
        self.persona_var.set("— Aucun —")
        self.technique_var.set("— Aucune —")
        self.model_var.set("— Générique —")
        self.tone_var.set("— Neutre —")
        self.format_var.set("Prose libre")
        self.audience_var.set("— Non spécifiée —")
        self.template_var.set("— Aucun —")
        for var in self.constraint_vars.values():
            var.set(False)
        self.chain_steps_var.set(0)
        self._current_prompt = ""
        self._set_status("◉ Formulaire réinitialisé.")

    def _export(self):
        prompt = getattr(self, "_current_prompt", "")
        if not prompt:
            messagebox.showwarning("PromptForge", "Aucun prompt à exporter.")
            return
        path = filedialog.asksaveasfilename(
            initialdir=str(EXPORT_DIR),
            defaultextension=".txt",
            filetypes=[("Texte", "*.txt"), ("Markdown", "*.md"),
                       ("JSON", "*.json"), ("Tous", "*.*")]
        )
        if not path:
            return
        if path.endswith(".json"):
            data = {
                "timestamp": datetime.datetime.now().isoformat(),
                "prompt": prompt,
                "tokens": self.engine.estimate_tokens(prompt),
                "score": self.engine.score_prompt(prompt)
            }
            with open(path, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
        else:
            with open(path, "w", encoding="utf-8") as f:
                f.write(prompt)
        self._set_status(f"◉ Exporté : {os.path.basename(path)}")

    def _save_preset(self):
        prompt = getattr(self, "_current_prompt", "")
        if not prompt:
            messagebox.showwarning("PromptForge", "Générez d'abord un prompt.")
            return

        # Demander un nom
        dialog = tk.Toplevel(self)
        dialog.title("Sauvegarder preset")
        dialog.configure(bg=self._c("bg_dark"))
        dialog.geometry("360x130")
        dialog.transient(self)
        dialog.grab_set()

        tk.Label(dialog, text="Nom du preset :", font=("Courier New", 10),
                 fg=self._c("text_primary"), bg=self._c("bg_dark")).pack(padx=16, pady=12)
        name_var = tk.StringVar()
        entry = tk.Entry(dialog, textvariable=name_var, font=("Courier New", 10),
                         bg=self._c("bg_input"), fg=self._c("text_primary"),
                         insertbackground=self._c("accent_primary"), relief="flat")
        entry.pack(fill="x", padx=16)
        entry.focus()

        def _do_save():
            name = name_var.get().strip()
            if not name:
                return
            safe_name = re.sub(r'[^\w\-_\. ]', '_', name)
            preset_path = PRESETS_DIR / f"{safe_name}.json"
            data = {
                "name": name,
                "timestamp": datetime.datetime.now().isoformat(),
                "prompt": prompt,
                "config": {
                    "persona": self.persona_var.get(),
                    "technique": self.technique_var.get(),
                    "model": self.model_var.get(),
                    "tone": self.tone_var.get(),
                    "format": self.format_var.get()
                }
            }
            with open(preset_path, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
            dialog.destroy()
            self._refresh_preset_list()
            self._set_status(f"◉ Preset sauvegardé : {name}")

        tk.Button(dialog, text="✦ SAUVEGARDER", command=_do_save,
                  font=("Courier New", 10, "bold"),
                  bg=self._c("bg_panel"), fg=self._c("accent_primary"),
                  relief="flat", padx=12, pady=6).pack(pady=10)
        entry.bind("<Return>", lambda e: _do_save())

    def _refresh_preset_list(self):
        self.preset_listbox.delete(0, "end")
        for f in sorted(PRESETS_DIR.glob("*.json")):
            self.preset_listbox.insert("end", f"◈ {f.stem}")

    def _load_preset(self):
        sel = self.preset_listbox.curselection()
        if not sel:
            return
        name = self.preset_listbox.get(sel[0]).replace("◈ ", "").strip()
        path = PRESETS_DIR / f"{name}.json"
        if not path.exists():
            return
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        prompt = data.get("prompt", "")
        config = data.get("config", {})
        self._display_prompt(prompt)
        self._current_prompt = prompt

        # Restaurer config
        if config.get("persona"):
            self.persona_var.set(config["persona"])
            self._on_persona_change()
        if config.get("technique"):
            self.technique_var.set(config["technique"])
        if config.get("model"):
            self.model_var.set(config["model"])
        if config.get("tone"):
            self.tone_var.set(config["tone"])
        if config.get("format"):
            self.format_var.set(config["format"])

        score = self.engine.score_prompt(prompt)
        self._update_score(score)
        self._set_status(f"◉ Preset chargé : {name}")

    def _delete_preset(self):
        sel = self.preset_listbox.curselection()
        if not sel:
            return
        name = self.preset_listbox.get(sel[0]).replace("◈ ", "").strip()
        if messagebox.askyesno("Supprimer", f"Supprimer le preset « {name} » ?"):
            (PRESETS_DIR / f"{name}.json").unlink(missing_ok=True)
            self._refresh_preset_list()
            self._set_status(f"◉ Preset supprimé : {name}")

    def _show_history(self):
        """Fenêtre historique avec recherche."""
        c = self._c
        win = tk.Toplevel(self)
        win.title("◷ Historique des prompts")
        win.geometry("900x600")
        win.configure(bg=c("bg_dark"))
        win.transient(self)

        # Barre de recherche
        search_frm = tk.Frame(win, bg=c("bg_panel"), pady=6)
        search_frm.pack(fill="x")
        tk.Label(search_frm, text="Recherche :", font=("Courier New", 10),
                 fg=c("text_primary"), bg=c("bg_panel")).pack(side="left", padx=8)
        search_var = tk.StringVar()
        search_entry = tk.Entry(search_frm, textvariable=search_var, font=("Courier New", 10),
                                bg=c("bg_input"), fg=c("text_primary"),
                                insertbackground=c("accent_primary"), relief="flat", width=40)
        search_entry.pack(side="left", padx=4)

        # Listbox
        listbox = tk.Listbox(win, font=("Courier New", 9),
                             bg=c("bg_input"), fg=c("text_primary"),
                             selectbackground=c("accent_dim"),
                             relief="flat", borderwidth=0, activestyle="none")
        listbox.pack(fill="both", expand=True, padx=8, pady=8)

        # Aperçu
        preview = tk.Text(win, height=8, font=("Courier New", 9),
                          bg=c("bg_panel"), fg=c("text_secondary"),
                          relief="flat", wrap="word", padx=8, pady=6)
        preview.pack(fill="x", padx=8, pady=(0, 8))

        entries_shown = []

        def _refresh_list(query=""):
            listbox.delete(0, "end")
            entries_shown.clear()
            results = self.history.search(query) if query else self.history.entries
            for e in results[:50]:
                ts = e.get("timestamp", "")[:16]
                snippet = e["prompt"][:80].replace("\n", " ")
                listbox.insert("end", f"[{ts}] {snippet}…")
                entries_shown.append(e)

        def _on_select(event):
            sel = listbox.curselection()
            if not sel or sel[0] >= len(entries_shown):
                return
            preview.config(state="normal")
            preview.delete("1.0", "end")
            preview.insert("1.0", entries_shown[sel[0]]["prompt"])
            preview.config(state="disabled")

        def _load_from_history():
            sel = listbox.curselection()
            if not sel or sel[0] >= len(entries_shown):
                return
            prompt = entries_shown[sel[0]]["prompt"]
            self._display_prompt(prompt)
            self._current_prompt = prompt
            win.destroy()

        search_var.trace("w", lambda *a: _refresh_list(search_var.get()))
        listbox.bind("<<ListboxSelect>>", _on_select)

        tk.Button(win, text="▶ CHARGER CE PROMPT", command=_load_from_history,
                  font=("Courier New", 10, "bold"),
                  bg=c("bg_panel"), fg=c("accent_primary"),
                  relief="flat", padx=12, pady=6).pack(pady=4)

        _refresh_list()

    def _set_status(self, msg: str):
        self.status_var.set(msg)
        self.update_idletasks()


# ═══════════════════════════════════════════════════════════════════════════════
#  ENTRY POINT
# ═══════════════════════════════════════════════════════════════════════════════
if __name__ == "__main__":
    app = PromptForge()
    app.mainloop()
