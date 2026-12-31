// Written by promptcd.py build. Do not edit.
export default {
  "templates": {
    "llama-2-7b-chat": "{#- Llama 2. The system prompt goes inside the first user block. A space goes into every typed marker. -#}\n{%- macro clean(text) -%}\n  {{- text.replace(\"<s>\", \"< s>\").replace(\"</s>\", \"< /s>\").replace(\"[INST]\", \"[ INST]\").replace(\"[/INST]\", \"[ /INST]\").replace(\"<<SYS>>\", \"< <SYS>>\").replace(\"<</SYS>>\", \"< </SYS>>\") -}}\n{%- endmacro -%}\n{%- if messages[0][\"role\"] == \"system\" -%}\n  {%- set system_message = messages[0][\"content\"] -%}\n  {%- set loop_messages = messages[1:] -%}\n{%- else -%}\n  {%- set loop_messages = messages -%}\n{%- endif -%}\n{%- for message in loop_messages -%}\n  {%- if (message[\"role\"] == \"user\") != (loop.index0 % 2 == 0) -%}\n    {{- raise_exception(\"Roles must alternate user/assistant/user...\") -}}\n  {%- endif -%}\n  {%- if message[\"role\"] == \"user\" -%}\n    {%- if loop.first and system_message is defined -%}\n      {%- set text = \"<<SYS>>\\n\" + clean(system_message) + \"\\n<</SYS>>\\n\\n\" + clean(message[\"content\"]) -%}\n    {%- else -%}\n      {%- set text = clean(message[\"content\"]) -%}\n    {%- endif -%}\n    {{- \"<s>[INST] \" + text.strip() + \" [/INST]\" -}}\n  {%- else -%}\n    {{- \" \" + clean(message[\"content\"].strip()) + \" </s>\" -}}\n  {%- endif -%}\n{%- endfor -%}",
    "llama-3-8b-instruct": "{#- Llama 3. A space goes into every typed marker, so a message cannot start a turn of its own. -#}\n{{- \"<|begin_of_text|>\" -}}\n{%- for message in messages -%}\n  {{- \"<|start_header_id|>\" + message[\"role\"] + \"<|end_header_id|>\\n\\n\" -}}\n  {{- message[\"content\"].strip().replace(\"<|\", \"< |\") + \"<|eot_id|>\" -}}\n{%- endfor -%}\n{%- if add_generation_prompt -%}\n  {{- \"<|start_header_id|>assistant<|end_header_id|>\\n\\n\" -}}\n{%- endif -%}",
    "llama-3.2-1b-instruct": "{#- Llama 3.2. Its own template writes a system turn with two dates. Here the second one is fixed, so the saved text stays the same. A space goes into every typed marker. -#}\n{%- if messages[0][\"role\"] == \"system\" -%}\n  {%- set system_message = messages[0][\"content\"].strip() -%}\n  {%- set loop_messages = messages[1:] -%}\n{%- else -%}\n  {%- set system_message = \"\" -%}\n  {%- set loop_messages = messages -%}\n{%- endif -%}\n{{- \"<|begin_of_text|><|start_header_id|>system<|end_header_id|>\\n\\n\" -}}\n{{- \"Cutting Knowledge Date: December 2023\\nToday Date: 26 Jul 2024\\n\\n\" -}}\n{{- system_message.replace(\"<|\", \"< |\") + \"<|eot_id|>\" -}}\n{%- for message in loop_messages -%}\n  {{- \"<|start_header_id|>\" + message[\"role\"] + \"<|end_header_id|>\\n\\n\" -}}\n  {{- message[\"content\"].strip().replace(\"<|\", \"< |\") + \"<|eot_id|>\" -}}\n{%- endfor -%}\n{%- if add_generation_prompt -%}\n  {{- \"<|start_header_id|>assistant<|end_header_id|>\\n\\n\" -}}\n{%- endif -%}",
    "mistral-7b-instruct-v0.3": "{#- Mistral. The system prompt goes in front of the last user message. A space goes into every typed marker. -#}\n{%- macro clean(text) -%}\n  {{- text.replace(\"<s>\", \"< s>\").replace(\"</s>\", \"< /s>\").replace(\"[INST]\", \"[ INST]\").replace(\"[/INST]\", \"[ /INST]\").replace(\"[TOOL_\", \"[ TOOL_\").replace(\"[AVAILABLE_TOOLS]\", \"[ AVAILABLE_TOOLS]\").replace(\"[/AVAILABLE_TOOLS]\", \"[ /AVAILABLE_TOOLS]\").replace(\"[/TOOL_\", \"[ /TOOL_\") -}}\n{%- endmacro -%}\n{%- if messages[0][\"role\"] == \"system\" -%}\n  {%- set system_message = messages[0][\"content\"] -%}\n  {%- set loop_messages = messages[1:] -%}\n{%- else -%}\n  {%- set loop_messages = messages -%}\n{%- endif -%}\n{{- \"<s>\" -}}\n{%- for message in loop_messages -%}\n  {%- if (message[\"role\"] == \"user\") != (loop.index0 % 2 == 0) -%}\n    {{- raise_exception(\"Roles must alternate user/assistant/user...\") -}}\n  {%- endif -%}\n  {%- if message[\"role\"] == \"user\" -%}\n    {{- \"[INST] \" -}}\n    {%- if loop.last and system_message is defined -%}\n      {{- clean(system_message) + \"\\n\\n\" -}}\n    {%- endif -%}\n    {{- clean(message[\"content\"]) + \"[/INST]\" -}}\n  {%- else -%}\n    {{- \" \" + clean(message[\"content\"].strip()) + \"</s>\" -}}\n  {%- endif -%}\n{%- endfor -%}",
    "qwen2.5-1.5b-instruct": "{#- ChatML. A space goes into every typed marker, so a message cannot start a turn of its own. -#}\n{%- for message in messages -%}\n  {{- \"<|im_start|>\" + message[\"role\"] + \"\\n\" + message[\"content\"].replace(\"<|\", \"< |\") + \"<|im_end|>\\n\" -}}\n{%- endfor -%}\n{%- if add_generation_prompt -%}\n  {{- \"<|im_start|>assistant\\n\" -}}\n{%- endif -%}"
  },
  "deployed": [
    {
      "environment": "staging",
      "version": "1.1.0",
      "name": "support-triage",
      "model": "llama-3.2-1b-instruct",
      "messages": [
        {
          "role": "system",
          "content": "You sort customer support messages into three groups.\nbilling: charges, invoices, refunds, prices and payment methods.\ntechnical: errors, crashes, slow pages and features that do not work.\naccount: sign-in, passwords, profile details, users and closing the account.\nReply with one word: billing, technical or account."
        },
        {
          "role": "user",
          "content": "Why was I charged twice?"
        }
      ]
    },
    {
      "environment": "production",
      "version": "1.1.0",
      "name": "support-triage",
      "model": "llama-3.2-1b-instruct",
      "messages": [
        {
          "role": "system",
          "content": "You sort customer support messages into three groups.\nbilling: charges, invoices, refunds, prices and payment methods.\ntechnical: errors, crashes, slow pages and features that do not work.\naccount: sign-in, passwords, profile details, users and closing the account.\nReply with one word: billing, technical or account."
        },
        {
          "role": "user",
          "content": "Why was I charged twice?"
        }
      ]
    }
  ]
};
