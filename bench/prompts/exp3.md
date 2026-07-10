Work ONLY in <ARENA> — do not read or write anything outside it.

The directory contains 5 ARC-AGI-2 abstract-reasoning tasks as JSON files. Each has "train" (input/output grid pairs demonstrating a transformation rule) and "test" (input grids only). Grids are 2D arrays of integers 0-9 (colors). Your job: for each task, infer the transformation rule from the training pairs and produce the exact output grid(s) for each test input.

Work advice: these are HARD. Visualize grids (print them with distinct characters per color), study all train pairs carefully, form a rule hypothesis, VERIFY your rule reproduces every train output exactly (write code to apply your rule and diff against train outputs — if it doesn't reproduce training exactly, your rule is wrong), then apply it to the test inputs. You may write any helper code you like. Budget your effort so you attempt ALL 5 tasks — an unverified best-guess prediction beats a missing one.

Deliverable: write a file predictions.json in your working directory with the shape:
{"<task_id>": [ <output grid for test[0]>, <output grid for test[1] if present> ], ...}
covering all 5 tasks (task_id = filename without .json). Every predicted grid must be a complete 2D array of ints. Update/rewrite this file as you finish each task so partial progress is never lost.

In your FINAL message: for each task, one or two sentences stating the rule you inferred and whether you verified it reproduces the training pairs exactly (be honest — say so if you are guessing). Then confirm predictions.json is written.
