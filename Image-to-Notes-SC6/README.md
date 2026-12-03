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

## Walk through the code

1. Open `app.py`. The Generate button submits the text and count to `generate()`. This function checks the count before changing any saved data.
2. Open `storage.py`. The program updates only the pages whose text changed, then joins `Sentence` with `Image` to read retained sentences in page order.
3. Open `notes.py`. A dictionary counts how often each word appears across all retained sentences. It skips common words like “the.” For each sentence, the score is the sum of its words’ frequencies divided by the number of words that counted. A sentence with no counted words gets zero.
4. Read the selection loop. It finds the best unselected score each time. It compares the two ratios using cross multiplication, so equal scores stay tied even when they have different denominators. It only replaces the current best when a later score is strictly higher. The last pass lists the winners in their original order.
5. Return to `storage.py`. The `Note` table stores the IDs of the selected sentences in order. A join retrieves each sentence and its source page when the browser reloads. The text changes and note changes save together in one transaction.

The selection loop checks at most `n × k` candidate positions for `n` retained sentences and `k` selected notes. This is easy to follow for a short handout. For much larger batches, sorting once or keeping a heap of the best candidates would avoid repeatedly scanning the whole list. Word frequency can also favor a repeated term even when an idea mentioned once is important.

## Run the checks

```bash
python -m unittest -v
```

The checks use temporary databases. They cover normal ranking (TC14), note count limits (TC15), tied scores (TC16), sentences with only common words (TC17), invalid counts (TC18), ranking after a correction (TC26), empty input, excluded sentences and reopening saved notes. This build combines applying the correction and generating notes in one button.

## Scope and source link

This is the single feature for the working session. The database uses the four related tables from Section C with only the fields this feature needs. Page labels stand in for source images until capture and OCR are connected. Duplicate review and PDF export are outside this checkpoint.

If your teacher asks for a **Link to source**, put the extracted source files in your IA repository and paste that repository’s link in the assignment. Leave out `.venv` and the generated database.

Flask handles browser requests and templates. SQLite stores the selected notes. The sentence scoring and selection are implemented in `notes.py`.

- [Flask Quickstart](https://flask.palletsprojects.com/en/stable/quickstart/)
- [SQLite foreign keys](https://www.sqlite.org/foreignkeys.html)

AI assistance: ChatGPT helped draft this checkpoint build, its tests and this guide.
