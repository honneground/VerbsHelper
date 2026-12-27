# Nihongo Katsuyo (日本語活用) - Japanese Inflection & Grammar Practice Tool

A pure local, lightweight, distraction-free Japanese inflection practice tool designed for rapid mastery of Japanese verbs and adjectives. Built around a **Multiple-Choice Inflection Card Selection** and **Transitive/Intransitive Matching** mechanism, it eliminates the need to install Japanese IMEs and prevents automated keyboard prediction autocomplete from spoiling answers.

---

## 🌟 Key Features

1. **Japanese vocabulary and reference datasets**:
   - Built on **JMdict (EDRDG)**, selected **NINJAL** definitions and case frames, and the JLPT reference levels of Jonathan Waller.
   - **Comprehensive Vocabulary Coverage**:
     - **Verbs and adjectives** use published JMdict-derived conjugation tables.
     - **Transitive and intransitive pairs** use NINJAL and attributed pairs from Tomoshi.
     - **Copula, particles, and counters** draw from JMdict-listed nouns, NINJAL annotated examples, and Wiktionary counter tables.
     - See the [training pool report](data/sources/TRAINING_POOL_REPORT.json) for active counts and entries without a Waller reference level.

2. **Form Names That Keep the Answer Hidden**:
   - Form names follow common textbook usage and leave out the Japanese ending, so the prompt does not give the answer away:
     - `Dictionary form` / `Plain negative` / `Plain past` / `Plain past negative`
     - `Polite present` / `Polite negative` / `Polite past` / `Polite past negative`
     - `Te-form` / `Potential` / `Passive` / `Causative` / `Volitional` / `Imperative`
     - `Ba conditional` / `Tara conditional`

3. **Targeted Practice Modules**:
   - 🌸 **Polite Form Drill**: Polite present, past, negative, past negative.
   - 🍃 **Plain Form Drill**: Dictionary form, plain negative, past, past negative.
   - ⚡ **Advanced Syntax Drill**: Te-form, potential, passive, causative, volitional, ba and tara conditionals, imperative.
   - 🔄 **Transitive ↔ Intransitive Drill**: Bi-directional matching across classic verb pairs.
   - 🎨 **Adjective Inflection Drill**: Complete inflections for い-adjectives and な-adjectives.
   - 📛 **Noun Modules (A/B/C)**: Copula inflections, particle collocations, and counter shifts.
   - 🎯 **All-in-One Comprehensive Challenge**: All 16 verb inflection forms combined.
   - 🎛️ **Custom Practice**: Choose verbs, adjectives or nouns, then the forms to start from and the forms to change them into. Each target form is asked equally often.
   - 📝 **Mistake Ledger Drill**: Target review requiring 2 consecutive correct answers to resolve.
   - 🚫 **Made-up answers (off by default)**: A setting that mixes in forms that do not exist, generated from common mistakes and crossed out after you answer. See [how they are generated](docs/DATA_DEPENDENCIES.md#made-up-answers).

4. **Streamlined Mobile PWA Experience**:
   - **Fixed 100dvh Canvas**: Zero vertical scroll required during drills.
   - **Infinite Practice Loop**: Fluid continuous drilling with instant exit to Home anytime.
   - **Multi-Level Selection**: Flexible multi-select filters across JLPT N5, N4, N3, N2, and N1.
   - **Dual Storage Persistence**: Synchronous localStorage + asynchronous IndexedDB guarantees progress safety on mobile browsers.

5. **Textbook-Grade Step-by-Step Derivation Rules**:
   - Every mistake immediately displays the exact phonological rule (euphonic changes/onbin, vowel shifts across column rows, irregular stems) for instant learning.

6. **Inflection-Level Mastery Matrix & Mistake Resolution Loop**:
   - A form counts as mastered after **2 correct answers in a row**, and stops counting after a mistake. The dashboard shows accuracy, mastered forms and the weakest forms.
   - In mistake review drills, a question must be **answered correctly 2 times consecutively** before it is permanently removed from the active mistake ledger. Open mistakes return a few questions later, also in normal practice.

---

## 🚀 Getting Started

### Method 1: Web App / Mobile PWA (GitHub Pages)
Visit the online app directly in any browser:
**[https://honneground.github.io/VerbsHelper/](https://honneground.github.io/VerbsHelper/)**

* **Mobile PWA Support**: Tap "Add to Home Screen" in Safari / Chrome to install it as an offline standalone app on your phone.
* **100% Offline**: Pre-caches the full question bank; works without internet access once loaded. A new release is announced on the menu and applied when you tap Update. Spoken Japanese depends on the voices your device provides.
* **Local Development**:
  ```bash
  cd web
  npm install
  npm run dev
  ```

### Method 2: Command Line (CLI)
```bash
python main.py
```

Progress moves between the CLI and the Web app: `--import-progress FILE` reads a Web backup, and `--export-progress FILE` writes a file the Web app can import.

Both clients accept only the current save version. A change to the save version resets settings and progress. Older backups cannot be imported.

### Method 3: Windows Batch Launcher
Double-click [`start.bat`](start.bat) in the root directory.

### Hotkey Shortcuts
* In the Main Menu, press **`L`** to quickly toggle the JLPT target level (N5 through N1, or ALL) without navigating sub-menus.
* During any question, enter **`q`** to skip the question and view the full grammatical derivation rule.

---

## 🧪 Development & Testing

```bash
# Python side: engine tests and dataset validation
python -m pip install -r requirements-dev.txt
python -X utf8 test_engine.py
python -X utf8 scripts/verify_datasets.py

# Web side (run inside web/)
npm test              # rebuilds the question bank, then runs the Vitest unit tests
npm run test:parity   # checks that Web and CLI generate identical questions
npm run build         # type-check + production PWA build
```

* The web app version comes from a single source: the `version` field in `web/package.json` (shown in Settings → About).
* `data/question_bank.json` is generated (git-ignored) by `scripts/build_question_bank.py`. The CLI reads it directly. The Web build generates per-kind JSON files from the same bank, loaded when practice starts and precached for offline use.
* CI (`.github/workflows/deploy.yml`) runs the dataset checks, parity test and build for pull requests and for `main`. Only `main` is deployed to GitHub Pages.

---

## 📜 License
Copyright (C) 2026 honneground. The code is free software under the [GNU General Public License](LICENSE), version 3 or (at your option) any later version, and comes without any warranty. The training data and the question bank are adapted from JMdict and other sources and distributed under [CC BY-SA 4.0](data/LICENSE.md). See the [data sources and build process](docs/DATA_DEPENDENCIES.md) and [third-party data notices](web/public/data-licenses.txt).
