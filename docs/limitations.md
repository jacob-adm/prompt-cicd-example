# Limitations

- **The saved text is not the answer.** A passing check means the model receives the text you reviewed. Only
  an evaluation says what a model does with it.
- **The evaluation is small.** It has 40 messages that I wrote, one model (Llama 3.2 1B, quantized) and one
  reply for each message. It compares versions of a prompt. It is not a benchmark.
- **No minimum score.** Production needs scores for the exact prompt, template and question files. The reviewer decides
  whether they are good enough.
- **An evaluation file is trusted.** The check needs a reply to every question and scores them again. It cannot
  tell whether a model really wrote the replies.
- **Broken-up markers stop one attack.** A user cannot add a turn by typing the markers listed in
  `templates/sources.json`. Reserved and unused markers are not listed. Your application sets the roles, and
  the templates trust them. A user can still ask for something harmful in plain words, so keep access rules outside the prompt.
- **The templates are short.** They match each model's own template on the ordinary conversations in `cases/`.
  They leave out tools, images and Qwen's default system prompt.
- **The date in the Llama 3.2 prompt is fixed.** The model's own template can write the current date. The one
  here always writes 26 Jul 2024, the date the model's template uses when it is given none.
- **The Llama models come from copies.** Meta's Llama repositories need an accepted licence, so the comparison uses
  the public copies named in `templates/sources.json`.
- **The page shows both environments.** In a real service, staging and production would be separate places.
