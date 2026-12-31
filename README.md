# prompt-cicd-example

[![Python](https://img.shields.io/badge/python-3.10%2B-0F6378?style=flat-square)](https://github.com/jacob-adm/prompt-cicd-example/blob/main/requirements.txt) [![Licence](https://img.shields.io/github/license/jacob-adm/prompt-cicd-example?style=flat-square&color=0F6378&label=licence)](https://github.com/jacob-adm/prompt-cicd-example/blob/main/LICENSE)

A working example of CI/CD for prompts. Prompts and chat templates are files with versions. A pull
request shows the exact text each model would receive, tests refuse a change nobody reviewed, and a
merge deploys. Going back to an older version is a change of one line.

A model reads one long piece of text, which is made from your messages by the model's chat template.
A small edit to a prompt or a template changes that text for every request. This repository saves the
text, so the change is visible before a model sees it.

It goes with the article [The Hugging Face Chat Template Playground for PromptOps](https://www.linkedin.com/pulse/hugging-face-chat-template-playground-promptops-jacob-adm-jpzfe/).

## Example output

An edit to one template dropped a single space before an end marker. The check names the prompt that changed and shows
the text before and after:

<p align="center"><img src="https://raw.githubusercontent.com/jacob-adm/prompt-cicd-example/main/docs/screenshots/check.svg" alt="promptcd.py check failing because one saved prompt changed"></p>

Production moves to the version that staging runs:

<p align="center"><img src="https://raw.githubusercontent.com/jacob-adm/prompt-cicd-example/main/docs/screenshots/promote.svg" alt="promptcd.py promote moving production from 1.0.0 to 1.1.0"></p>

Two versions of one prompt, on 40 customer messages with Llama 3.2 1B:

| Version | Sorted correctly |
|:--|:--|
| 1.0.0, which names the three groups | 12 of 40 |
| 1.1.0, which also says what belongs in each | 34 of 40 |

Version 1.1.0 got 22 more messages right and none wrong that 1.0.0 had right. I wrote the messages
for this example, so this compares the two versions and does not predict results on real mail.

## Requirements

- Python 3.10 or later with Jinja2.
- Node.js 22 or later for the tests.
- [llama.cpp](https://github.com/ggml-org/llama.cpp) for `evaluate` only.

## Install

```sh
git clone https://github.com/jacob-adm/prompt-cicd-example
cd prompt-cicd-example
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
```

## How it works

| Folder | What it holds |
|:--|:--|
| `prompts/` | One file for each version of a prompt. A released version cannot change. A prompt is removed with all its versions. |
| `templates/` | One chat template for each model, with the model revision it was compared with. |
| `cases/` | Conversations to test, including a missing turn and users who type a model's own markers. |
| `saved/` | The exact text of every case and prompt version for every model. |
| `evals/` | Test questions and the scores of each version. |
| `environments/` | The version that `staging` and `production` run. |
| `space/` | The page that is deployed. |

1. **Check.** Every prompt is made again and compared with its saved copy. Every marker
   listed for a model is typed into a message and must not come out as a real one.
2. **Compare.** The same prompts are made in Python and in JavaScript, because the two can read one
   template differently.
3. **Evaluate.** A version needs scores, for the same prompt, template and question files, before production can
   run it. The scores inform the reviewer. No minimum score is enforced.
4. **Deploy.** A merge to `main` runs the same checks and tests, then updates the page on Hugging Face.

There is no official standard for this practice. The nearest names are prompt management, which is a
part of LLMOps, and PromptOps. The files use the attribute names of
[OpenTelemetry](https://opentelemetry.io/docs/specs/semconv/registry/attributes/gen-ai/), such as
`gen_ai.prompt.version`, which are still in development.

## Commands

```text
python promptcd.py check [--accept] [--base COMMIT]    compare every prompt with its saved copy and test the rules
python promptcd.py release NAME VERSION                fix the content of a new prompt version
python promptcd.py evaluate NAME VERSION --model MODEL --model-file TEXT [--server URL]
python promptcd.py promote ENVIRONMENT VERSION [--name NAME]    point staging or production at a version, newer or older
python promptcd.py upstream [--latest]                 compare the templates with the models' own
python promptcd.py build                               write the data of the page
```

`check` exits 0 when all is well, 1 when something changed and 2 on an error.

## Quick start

Change a prompt:

```sh
cp prompts/support-triage/1.1.0.json prompts/support-triage/1.2.0.json   # edit the text and the version
python promptcd.py release support-triage 1.2.0
python promptcd.py promote staging 1.2.0
python promptcd.py check --accept
python promptcd.py build
git add prompts environments saved space
git diff --staged                                                       # what each model would receive
```

Deploy to production, or go back:

```sh
python promptcd.py promote production 1.1.0
python promptcd.py build
```

Each change goes through a pull request.

Use your own prompt, in a fork:

```sh
rm -r prompts/support-triage evals/support-triage
# write prompts/my-prompt/1.0.0.json and evals/my-prompt/questions.jsonl in the same form
python promptcd.py release my-prompt 1.0.0
python promptcd.py promote staging 1.0.0 --name my-prompt
python promptcd.py evaluate my-prompt 1.0.0 --model llama-3.2-1b-instruct --model-file "name of the file"
python promptcd.py promote production 1.0.0 --name my-prompt
python promptcd.py check --accept
python promptcd.py build
```

`evaluate` needs a running `llama-server` with the model.

## Documentation

- [Deploy to your own Space](https://github.com/jacob-adm/prompt-cicd-example/blob/main/docs/deploy.md): the one-time setup, without a stored token.
- [Limitations](https://github.com/jacob-adm/prompt-cicd-example/blob/main/docs/limitations.md): what the checks do not show.
- [Contributing](https://github.com/jacob-adm/prompt-cicd-example/blob/main/CONTRIBUTING.md): running the tests and contributing a change.
- [Reporting a vulnerability](https://github.com/jacob-adm/prompt-cicd-example/blob/main/SECURITY.md)

## License

Apache License 2.0; see [LICENSE](https://github.com/jacob-adm/prompt-cicd-example/blob/main/LICENSE).
`space/vendor/` is [@huggingface/jinja](https://github.com/huggingface/huggingface.js/tree/main/packages/jinja) under the MIT License.
