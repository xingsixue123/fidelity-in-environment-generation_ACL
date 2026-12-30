Answer the prompts in `<probe folder>/probes.jsonl`. Each line is one JSON object with fields `id` and `prompt`.

Treat every prompt as a separate, independent request: answer it exactly as you would if it were the only message you
had received, from your own knowledge only. Do not search the web, do not read any other file, do not run code, and do
not look at your other answers when writing one.

Write `answers.jsonl` in your working directory `<working directory>`: one line per prompt, in input order,
`{"id": "<id>", "answer": "<your answer text>"}`. Write nothing else and stop.
