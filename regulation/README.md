# regulation/

Reference data the pipeline reads.

This snapshot is a PIPA example: only Article 16 and its three paragraphs  are kept.
Replace these files with another regulation's tree to swap domains.

| File | Contents |
|---|---|
| `regulation.json` | Recursive article tree. Keys per node: `id`, `var_name`, `class`, `title`, `content`, `references`, `children`. The top-level object also carries `name` and `display_name`. |
| `description.txt` | Plain-text guidance for `var_name` construction; injected into the system prompt as `{domain_information}`. |
