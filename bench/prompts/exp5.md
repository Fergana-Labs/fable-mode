Work ONLY in <ARENA> — do not read or write anything outside it, EXCEPT you may execute <PATH-TO>/venv/bin/python (install PIL/Pillow, numpy, matplotlib into it first) for any image processing you need.

The directory contains three chart images (vision_chart1.png, vision_chart2.png, vision_chart3.png) and README.txt describing the required output schema. The images come from a degraded scanning pipeline — they may be rotated, flipped, noisy, blurred, or low-contrast. Every data value IS printed somewhere on each chart.

Your task: extract ALL data values exactly as printed (1 decimal place) and write extraction.json in your working directory following the README schema exactly. Accuracy is scored per value against ground truth — a wrong value scores zero, so verify carefully. Use whatever image processing helps (rotate, flip, crop, zoom regions and re-read them, enhance contrast, denoise). You can view images by reading the PNG files directly, including any processed crops you save.

In your FINAL message: state per chart what degradation you found, how you handled it, and your confidence per chart. Confirm extraction.json is written and matches the schema.
