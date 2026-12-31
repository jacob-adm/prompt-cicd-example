---
title: Chat template examples
emoji: 💬
colorFrom: green
colorTo: blue
sdk: static
app_file: index.html
pinned: false
license: apache-2.0
short_description: See the exact text a chat model receives
---

You send a chat model a list of messages, but the model reads one long piece of text. A chat template turns the messages into that text. This page has five working examples of what a template does, how it goes wrong, and how a prompt is versioned and deployed.

## How to use it

1. Choose an example and compare its versions.
2. Change the messages or the template. The prompt updates as you type.
3. Read the two checks under the prompt. They show whether a message is missing and whether a message brought markers of its own.

## The examples

| Example | What it shows |
|:--|:--|
| The missing system prompt | A template that drops the instructions without an error |
| The role check that fails only in Python | A check that passes in the playground and refuses valid conversations in transformers |
| One conversation, four formats | The same messages for Mistral 7B v0.3, Llama 2, Llama 3 and Qwen2.5 |
| The forged system turn | A user who types the template's own markers |
| A prompt, versioned and deployed | What staging and production run now |

They go with my article, [The Hugging Face Chat Template Playground for PromptOps](https://www.linkedin.com/pulse/hugging-face-chat-template-playground-promptops-jacob-adm-jpzfe/).

## Where it comes from

This page is deployed from [prompt-cicd-example](https://github.com/jacob-adm/prompt-cicd-example), which holds the prompts, templates and checks. Change them there, not here.

It runs [@huggingface/jinja](https://github.com/huggingface/huggingface.js/tree/main/packages/jinja) 0.5.13 in your browser, unchanged, under the MIT License in `vendor/`. It does not run a model, and it is blocked from sending what you type anywhere.
