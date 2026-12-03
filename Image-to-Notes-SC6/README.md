# Image to Notes Camera: Criterion D checkpoint

This build implements **SC6**: select the requested number of highest-scoring sentences, or all if fewer exist, and display them in source order. It starts with corrected text because the camera and OCR come before this feature. The two sample source pages are editable, so you can try the ranking on your own text.

## Run it

Extract the ZIP and open Terminal in the `Image-to-Notes-SC6` folder. Run these commands on your Mac:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python app.py
```

Open [http://127.0.0.1:5050](http://127.0.0.1:5050) in your browser. The first launch creates `image_to_notes.db` and loads the sample text. After installing Flask, the demo runs without internet. Press Ctrl+C in Terminal to stop it. Restarting it keeps your saved text and notes.

## Show the feature

1. Leave the sample text in place and request **2** sentences. The notes show “Cells release energy.” followed by “The energy moves.”
2. Request **5**. You get all three sentences in source order because only three are available.
3. Enter **0** or **two**. The page explains that the count needs to be a positive whole number. The prior saved notes stay visible.
4. Stop and restart the program. Open the same page to show that SQLite kept the notes and the original source order.

| Original sentence | Score |
| --- | ---: |
| S1: Plants grow. | 1 |
| S2: Cells release energy. | 4/3 |
| S3: The energy moves. | 3/2 |

“Energy” appears twice across the retained text. Every other word that counts appears once. The program picks S3 and S2 because they score the highest, then lists S2 before S3 because that is how they appeared in the source pages.
