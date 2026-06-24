# ╔══════════════════════════════════════════════════════╗
# ║   PROMPTFORGE v2.0 — INGEN Systems / DSI             ║
# ║   Ultra-Powerful Prompt Engineering Studio           ║
# ╚══════════════════════════════════════════════════════╝

```
╔═══╗ ╦═╗╔═╗╔╦╗╔═╗╔╦╗╔═╗╔═╗╦═╗╔═╗╔═╗
╠═══╝ ╠╦╝║ ║║║║╠═╝ ║ ╠╣ ║ ║╠╦╝║ ╦║╣ 
╚═══╝ ╩╚═╚═╝╩ ╩╩   ╩ ╚  ╚═╝╩╚═╚═╝╚═╝
          INGEN Systems / DSI — v2.0
```

---

## Architecture

```
PromptForge/
├── promptforge.py          ← Application principale (Tkinter)
├── configs/
│   ├── settings.json       ← UI, thème, raccourcis, features
│   ├── techniques.json     ← Techniques de raisonnement (CoT, ToT, ReAct…)
│   ├── personas.json       ← Rôles/experts assignables
│   ├── models.json         ← Profils LLM et styles de prompt
│   ├── modifiers.json      ← Tons, formats de sortie, contraintes, audiences
│   └── templates.json      ← Templates métier prédéfinis
├── presets/                ← Configurations sauvegardées (JSON)
├── exports/                ← Prompts exportés (txt/md/json)
└── history.json            ← Historique auto (100 dernières générations)
```

---

## Fonctionnalités

### Modules de construction de prompt
| Module | Description |
|--------|-------------|
| **Persona / Rôle** | Assigne un expert (Senior Dev, SCADA, Ophtalmo, Worldbuilder…) |
| **Technique** | Zero-Shot, Few-Shot, CoT, ToT, ReAct, Maïeutique, Self-Consistency… |
| **Ton** | Expert, Pédagogique, Concis, Créatif, Cyberpunk/INGEN… |
| **Format de sortie** | Prose, JSON, XML, Markdown, Tableau, Code seul, Rapport… |
| **Contraintes** | Anti-hallucination, Citer sources, Forcer langue, Sans préambule… |
| **Audience** | Développeur, Clinicien, Étudiant, Autre LLM (pipeline AI)… |
| **Modèle cible** | Adapte le style au modèle (Claude, GPT-4o, Qwen, Mistral…) |
| **Contexte additionnel** | Lore, données métier, contraintes de projet |
| **Few-Shot Examples** | Paires Input→Output pour guider le modèle |
| **Chain steps** | Décomposition guidée en N étapes |
| **Snippet libre** | Fragment custom ajouté en fin de prompt |

### Templates métier inclus
- 🔍 **Code Review Expert** — Analyse approfondie avec score /10
- 🐛 **Bug Hunter** — Diagnostic + correction + test de régression
- 🏥 **Documentation Clinique** — Format réglementaire (MDR/EN 62304)
- 🌌 **World Builder** — Univers SF cohérent avec lexique
- ⚙️ **Migration Assembly Legacy** — DOS 16-bit → Win32/Win64
- 🧠 **Optimiseur de Prompt** — Améliore un prompt existant

### Fonctionnalités avancées
- **Score de qualité automatique** (5 dimensions : clarté, technique, contexte, format, contraintes)
- **Compteur de tokens** estimé en temps réel
- **Historique** searchable (100 entrées max, fichier JSON)
- **Presets** — Sauvegarder/charger/supprimer des configurations complètes
- **Export** — txt, Markdown, JSON (avec métadonnées + score)
- **Colorisation syntaxique** dans la zone de sortie
- **Animation de titre** ASCII phosphore
- **Raccourcis clavier** complets

### Raccourcis clavier
| Raccourci | Action |
|-----------|--------|
| `Ctrl+Entrée` | Générer |
| `Ctrl+Shift+C` | Copier le prompt |
| `Ctrl+L` | Effacer tout |
| `Ctrl+S` | Sauver preset |
| `Ctrl+E` | Exporter |
| `Ctrl+H` | Ouvrir historique |

---

## Extension via JSON

Tout est extensible sans toucher au code Python :

### Ajouter une technique (`configs/techniques.json`)
```json
{
  "id": "my_technique",
  "label": "Ma Technique Custom",
  "category": "reasoning",
  "description": "Description de la technique.",
  "prefix": "Texte ajouté AVANT la tâche.\n",
  "suffix": "\nTexte ajouté APRÈS la tâche.",
  "tags": ["custom", "avancé"]
}
```

### Ajouter un persona (`configs/personas.json`)
```json
{
  "id": "my_expert",
  "label": "Mon Expert Custom",
  "category": "tech",
  "icon": "🔧",
  "system_prefix": "Tu es un expert en ...",
  "tone": "technique, rigoureux"
}
```

### Ajouter un template métier (`configs/templates.json`)
```json
{
  "id": "my_template",
  "label": "Mon Template",
  "category": "development",
  "icon": "🛠️",
  "description": "Ce template fait ...",
  "template": "Tu es un expert en {domaine}.\n\nAnalyse : {sujet}\n\nFournis : ...",
  "variables": ["domaine", "sujet"],
  "tags": ["custom"]
}
```

### Ajouter un modèle LLM (`configs/models.json`)
```json
{
  "id": "my_model",
  "label": "Mon LLM Local",
  "provider": "Local",
  "context_window": 32000,
  "strengths": ["code", "analyse"],
  "optimal_params": {"temperature": 0.5, "max_tokens": 2048},
  "prompt_style": "alpaca",
  "special_notes": "Notes spécifiques à ce modèle."
}
```

---

## Prérequis & Installation

```bash
# Python 3.8+ requis
# Tkinter inclus avec Python standard (pas de pip requis)

git clone https://github.com/doktornand/PromptForge
cd PromptForge
python promptforge.py
```

---

## Score de qualité — Dimensions

| Dimension | Critères |
|-----------|----------|
| **Clarté** | Sections `##`, mot-clé "tâche", longueur > 200 chars |
| **Technique** | Présence de mots-clés de raisonnement (étape, analyse, CoT…) |
| **Contexte** | Longueur globale, section contexte, exemples |
| **Format** | JSON/XML/Markdown/tableau/rapport mentionnés |
| **Contraintes** | Garde-fous actifs (évite, uniquement, limit…) |
| **Total** | Moyenne des 5 dimensions, affiché avec barre ASCII |

---

*INGEN Systems / DSI — PromptForge v2.0*
*"The prompt is the program."*
