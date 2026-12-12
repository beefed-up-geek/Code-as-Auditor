# Preparing regulation inputs locally

This repository includes only an invented regulation as a format example.
It does not distribute the authors' processed regulatory texts for the EU AI Act,
GDPR, or Korean PIPA. The pipeline does not download or parse official HTML/PDF
automatically; prepare the JSON tree locally using the steps below.

## 1. Get the official text and select a version

| Regulation | Official source |
|---|---|
| EU AI Act | [EUR-Lex, Regulation (EU) 2024/1689](https://eur-lex.europa.eu/eli/reg/2024/1689/oj) |
| GDPR | [EUR-Lex, Regulation (EU) 2016/679](https://eur-lex.europa.eu/eli/reg/2016/679/oj) |
| Korean PIPA | [Korean Law Information Center, 개인정보 보호법](https://www.law.go.kr/lsInfoP.do?lsId=011357&ancYnChk=0#0000) |

Choose the language and version applicable to the case. For historical cases,
do not substitute today's consolidated text by default. Record the source URL,
language and effective date/version alongside the files.

## 2. Parse articles, paragraphs, and cross-references

1. Extract the article body from the official HTML/XML or text. Exclude
   navigation, headers, and other page furniture. If extracting from PDF, check
   for missing numbering and broken reading order.
2. Split the text into one tree per article. Nest paragraphs and points under
   their actual parents via `children`, retaining the original order and
   numbering. Keep the text of each provision in its own node's `content`.
3. Give every node a unique `id` and Python-safe `var_name`. For example use
   `Article 6` / `LAW_A6`, and `Article 6 (1)` / `LAW_A6_1` for its child.
   Child IDs must begin with the exact parent ID followed by a space: the
   code renderer uses the ID prefix to reconstruct the hierarchy.
4. Map explicit cross-references to node names (e.g. `["LAW_A7"]`), not
   URLs or raw citations. Include each referenced article's tree when it is
   needed as context, even if it isn't in `targets`. Prefer canonical article
   references for reliable resolution. Leave `references` and `children` as
   empty lists where they don't apply.

The UTF-8 file [regulation.json](regulation.json) is a complete synthetic example.
The top-level object has `name`, `display_name`, and `articles`.
Every node in that example has `id`, `var_name`, `class`, `title`, `content`,
`references`, and `children`. Use `"article"` (or `"조"` for PIPA) for article
nodes so that the loader can retrieve enclosing-article context.

## 3. Add two local files per regulation and point the config at them

For example, from the repository root:

```bash
mkdir -p regulation/local/gdpr artifacts
cp src/regulation_to_code/config.yaml regulation/local/gdpr.local.yaml
```

- Save the parsed JSON tree as `regulation/local/gdpr/regulation.json`.
- Create `regulation/local/gdpr/description.txt` with notes you write yourself:
  the selected version, numbering conventions, and any domain-specific guidance
  for the model. This text is included in the prompt.
- In `regulation/local/gdpr.local.yaml`, replace the `regulation:` block below.
  Keep the model and feedback loop sections from the copied config. Set
  `targets` to existing `var_name` values. Replace or omit the sample baseline
  variables when they do not apply.

```yaml
regulation:
  path: regulation/local/gdpr/regulation.json
  description_path: regulation/local/gdpr/description.txt
  targets: [LAW_A6]
  base_variables: []
```

The paths in this block are relative to the repository root, not to the YAML
file. For other regulations use another subdirectory (e.g. `ai-act`, `pipa`)
and update both paths and the target list.

```bash
python -m json.tool regulation/local/gdpr/regulation.json > /dev/null
python -m src.regulation_to_code \
  --config regulation/local/gdpr.local.yaml \
  --output artifacts/gdpr_scaffold.py
```

Check the parsed tree and cross-references before running the model; JSON syntax
validation alone does not check them. Keep local regulatory inputs and generated
scaffolds out of version control. The default config uses the invented sample;
it does not reproduce a paper experiment.
