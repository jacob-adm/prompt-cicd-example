# Security

The command reads files in this repository. `evaluate` sends prompts to the server you name, and `upstream`
reads public files from Hugging Face and renders their templates in Jinja's sandbox. The page runs in the
browser and its policy blocks it from sending anything. See [Limitations](docs/limitations.md).

## Reporting a vulnerability

Please report security problems privately, through GitHub's "Report a vulnerability" button on the
repository's Security tab. Please do not open a public issue. You can expect a reply within a week.
