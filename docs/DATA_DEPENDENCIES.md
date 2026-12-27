# VerbsHelper data dependencies

The Python CLI reads `question_bank.json`, which is compiled from the files in `data/`. The Web build turns the same bank into a small index and one set of JSON files per question type, loaded when practice starts. Vocabulary and question generation use local data only. The site serves these files on the first visit, and practice works offline once the PWA has cached them. Spoken Japanese depends on the voices provided by the browser and device.

## Sources

| Source | Snapshot | License | Used for |
| --- | --- | --- | --- |
| [EDRDG JMdict (edition with examples)](https://github.com/scriptin/jmdict-simplified/releases/tag/3.6.2%2B20261109214828) | `3.6.2+20261109214828` | CC BY-SA 4.0 | Entry IDs, English senses, readings and part-of-speech matching. Its example sentences are only used locally to rule out made-up answers and are not published with the project |
| [Jonathan Waller JLPT lists](https://github.com/stephenmk/yomitan-jlpt-vocab#attribution) | Five CSV files at `b062d4e` | Waller CC BY; JMdict-linked edition CC BY-SA 4.0 | N5–N1 reference levels and the choice of copula nouns |
| [Japanese Language Data conjugation tables](https://github.com/jkindrix/japanese-language-data/tree/04014e06019fc9d4af76e6dbb64ec709fe863c4d/data/grammar) | `04014e0` | CC BY-SA 4.0 | Verb and adjective forms |
| [Tomoshi open data](https://github.com/tomoshi-app/tomoshi-dict-data/releases/tag/v2026-11-16) | `2026-11-16` | CC BY-SA 4.0 | Additional Chinese glosses and candidate transitive/intransitive pairs |
| [Wiktionary counter appendix](https://en.wiktionary.org/w/index.php?title=Appendix:Japanese_counters&oldid=68894268) | `68894268` | CC BY-SA | Readings of number and counter combinations |
| [NINJAL Basic Verbs Database](https://doi.org/10.15084/0002000614) | `2026.02` | CC BY 4.0 | Japanese verb definitions and linked transitive/intransitive pairs |
| [NINJAL Case Particle Database](https://doi.org/10.15084/0002000644) | `2026.04` | CC BY 4.0 | Particle annotations, original sentences and semantic roles for the particle questions |
| [Japanese Wiktionary, extracted by Wiktextract / Kaikki.org](https://kaikki.org/jawiktionary/rawdata.html) | Export recorded in the manifest | CC BY-SA 4.0, partly also GFDL | Broad-coverage Japanese definitions |
| [Japanese WordNet](https://github.com/bond-lab/wnja/releases/tag/v2.1) | `2.1` | Japanese WordNet License | Japanese definitions that Wiktionary does not cover |

The [data credits and licenses](../web/public/data-licenses.txt) are published with the web app. File names, download addresses, sizes and SHA-256 hashes are recorded in [SOURCES_MANIFEST.json](../data/sources/SOURCES_MANIFEST.json).

## Fetching, building offline and verifying

```bash
python -m pip install -r scripts/requirements-data.txt
python -X utf8 scripts/fetch_external_sources.py
python -X utf8 scripts/build_training_datasets.py
python -X utf8 scripts/verify_datasets.py
python -m pip install -r requirements-dev.txt
python -X utf8 test_engine.py
```

- The fetch script verifies cached and newly downloaded files. `--force` downloads the snapshots named in the manifest again and replaces a cached file only after it passes verification. The Wiktionary export has a rolling address, so once its content changes, an older version can only be reproduced from a saved copy. Review the manifest together with the generated data when updating a snapshot. If the Wiktionary snapshot is not available locally, the build keeps the matching definitions from the published data and processes the other sources as usual.
- The build checks every snapshot against the manifest first. The generated training JSON is part of the repository, so running the app, building the Web version and using the CLI need no import. The entry point for a full import is `build_training_datasets.py`.
- The [training pool report](../data/sources/TRAINING_POOL_REPORT.json) lists the active entries of each mode and how many have no level. Imported entries carry `training_source`; entries with a level also carry `level_source`.

### Updating JMdict

The EDRDG license requires software that uses JMdict to update its data regularly. The [JMdict update reminder](../.github/workflows/jmdict-update.yml) checks once a month and opens an issue when a newer snapshot exists. To update:

```bash
python -X utf8 scripts/update_jmdict.py
python -X utf8 scripts/fetch_external_sources.py
python -X utf8 scripts/build_training_datasets.py
python -X utf8 scripts/build_decoy_exclusions.py
python -X utf8 scripts/verify_datasets.py
```

`update_jmdict.py` pins JMdict to the latest release, taking the size and SHA-256 hash from the GitHub release. With `--check` it only compares versions. Before committing, review the changes in the generated data and update the snapshot version in the table above. If entry IDs were removed, treat it as an incompatible change and raise the save version.

## Training data and senses

| Mode | Basis |
| --- | --- |
| Polite, plain, advanced and mixed verbs | The complete upstream conjugation tables, matched with JMdict for a modern entry and conjugation class, with the glosses of the matching sense |
| Adjectives | い-adjectives and な-adjectives from the same tables, with modern senses and part of speech checked against JMdict |
| Copula | Nouns from the Waller lists plus modern nouns that JMdict marks as common, deduplicated by JMdict ID. The first modern sense must be a noun, pronoun or numeral. The nine copula endings are stored in `grammar_rules.json` and attached by both engines, not stored per word |
| Transitive/intransitive pairs | Pairs that are linked in the NINJAL verb database and share an argument in the particle corpus, plus two-way pairs that Tomoshi marks as `author` or `authority`. Spelling, reading and transitivity of both sides are checked against JMdict. Answer options leave out other known partners of the verb |
| Particles | Argument particles in original NINJAL sentences whose position in the text can be verified. The hint fills the argument, predicate and semantic role annotated in the source into one sentence pattern. A setting shows it before answering, and the same text appears afterwards. Prompts that have different answers in the source are dropped. Other argument particles recorded with the same verb are not used as wrong answers, and が or を is left out when it could also fit because the sentence does not state its subject or object. Sentences with fewer than two wrong answers left are not used. The question asks for the particle in the original sentence |
| Counters | Number and counter combinations with an unambiguous reading in the Wiktionary tables. Options are readings of the same counter with other numbers and of other counters with the same number, all of them recorded in the tables. Readings equivalent to the correct one are not used as wrong answers |

JLPT levels follow Waller's community lists. An entry with several levels gets the easiest one. A pair gets the harder of its two levels and only counts as levelled if both sides have one. Particle questions take their level from the matching verb, for filtering only. Entries without a match have no level. A setting, on by default, includes them when all levels are selected; when it is off, normal practice uses levelled entries only. The counter tables carry no JLPT levels, so that mode needs the setting to be on. The organisers have not published a full vocabulary list since the test was revised ([official JLPT FAQ](https://www.jlpt.jp/sp/e/faq/)).

JMdict provides the English senses. Japanese verb definitions come from the NINJAL verb database first, with Japanese Wiktionary and WordNet filling the rest. Senses that JMdict tags as slang, derogatory, argot and the like are not used as the main gloss, and senses keep the order of JMdict. Chinese glosses come from Tomoshi, matched on the same English sense. Tomoshi states that its Chinese glosses were produced and reviewed with the help of a model. Where no translation is found, the field stays empty and the app can show the English gloss. NINJAL sentences are shown in the Japanese of the corpus.

## Build output and saves

[`scripts/build_question_bank.py`](../scripts/build_question_bank.py) compiles prompts, readings, option order, answers, glosses and explanations into `data/question_bank.json`, which is git-ignored. Starting the CLI and running `npm run dev` or `npm run build` create or update the local bank, so the Web build needs Python. The Web build writes JSON files per question type and splits any type larger than 4 MiB. The PWA caches every part in advance, and the build checks the list. After editing the word lists or rules, rebuild the Web app and restart the CLI.

`npm --prefix web run test:parity` runs both engines, compares every field of their questions, and checks fixed-seed sequences and mistake review in every practice mode, including custom practice and made-up answers.

The same bank version, mode, levels, language, reference form, number of options and seed reproduce the same sequence. For example, start the CLI with the command below and choose a practice mode. Then open the Web app with `?seed=42&options=4` and choose the same mode, levels, language and the ます form. A CLI batch matches the beginning of continuous practice on the Web.

```bash
python main.py --seed 42 --levels N5 N4 --reference-form masu --options-count 4
```

The question ID and the seed determine which options are drawn and where the answer appears, so both clients agree.

The CLI stores progress in `user_data/progress.json`, the Web app in `localStorage` and IndexedDB. Both use the [same save version](../data/progress_format.json) and can exchange progress with the commands below. An incompatible change to the question bank or save format raises the save version. After such an update, both start from default settings and empty progress, and older backups cannot be imported. The CLI keeps a damaged file and tries to restore a backup of the same version.

```bash
python main.py --import-progress verbshelper_backup.json
python main.py --export-progress cli_progress.json
```

The archives in `data/sources/` are used for building and checking. `kana_forms` stays in the word lists; questions use the `forms` data and the reading logic of the engine.

## Made-up answers

By default every option is a real form. With the made-up answers setting on, up to half of the wrong options (rounded up) for verbs, adjectives and the copula are replaced with forms that do not exist, and are crossed out after answering. Pairs, particles and counters are not affected.

- [`decoy_rules.py`](../decoy_rules.py) generates these forms from common mistakes: endings of another conjugation class (食べって, 帰ない), a missing or wrong sound change (書きて, 書んで), the wrong vowel row (書きない), an ending attached directly to the dictionary form (書くない), and mixing up the two adjective types (高いだった, 静かくない). Endings are taken from the conjugation tables; nothing is written or reviewed word by word. Forms common in speech, such as 食べれる, are not generated.
- [`scripts/build_decoy_exclusions.py`](../scripts/build_decoy_exclusions.py) checks the results against every JMdict entry and its conjugated forms, and searches the JMdict example sentences. Forms that really exist are written to `data/decoy_exclusions.json` and never appear as made-up answers. A word with no usable made-up form keeps real forms.
- Run that script again after changing the verb or adjective data, `grammar_rules.json` or the generation rules. `verify_datasets.py` reports an outdated exclusion list.
