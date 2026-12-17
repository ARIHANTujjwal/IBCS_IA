# Image to Notes Camera

December 2026 software prototype. This is a separate build from the text-only SC6 checkpoint.
It stores its own handouts.db and does not read or migrate image_to_notes.db. Start with
the sample project. Files stay on the computer running Flask.

## Start on a Mac

Unzip the package first. In Terminal type cd followed by a space, drag the Image-to-Notes
folder into the window and press Return. You should see app.py when you run ls. Stop the
old Flask server with Control+C if it is still using port 5050.

Install Tesseract with English language data. If you use Homebrew, run:

    brew install tesseract
    tesseract --list-langs

Check for eng. If Tesseract is unavailable you can still type text beside the photos.
Use a current Python 3 installation. Run the following lines from the project folder:

    python3 -m venv .venv
    source .venv/bin/activate
    python -m pip install -r requirements.txt
    python app.py

Open http://127.0.0.1:5050/ in your browser. Stop with Control+C. Next time activate the
same environment and run python app.py. The project list and notes persist on disk.

## Reproduce the result

1. Click Open sample project. Both PNG files go through the real OCR process.
2. Page 1 should say "Plants grow. Cells release energy." and page 2 "The energy moves."
   Check and correct the words, then choose Save and review sentences.
3. Request 2 notes. Check the scores 1.333 and 1.500, the original images and the PDF.
4. Try 5 and then 0. Three notes remain after the error. Reopen from All projects.
5. In a separate sample, change page 1 to "Cells release energy during respiration."
   and page 2 to "Cells release energy during." Save and review. The result is 4/5.
   Uncheck the second sentence and ask for two. Only the first one should remain.

The two small images were typeset for this project. They are not photographs. To try a
real handout create a new project, choose JPEG or PNG images and select Import and read.
Clear, upright, single-column printed English works best. Each file must be at most 8 MiB
and 24 million pixels. A project allows ten pages, 12,000 characters per page and 350
sentences. A change to page order, page content or text resets choices and notes.

## Check the code

    python -m pip install -r requirements-test.txt
    python -m unittest -v test_project
    python walkthrough.py

The suite uses temporary databases. Tests require Tesseract with English installed.
The walkthrough uses Flask's test client. Press Return between stages. It does not use
the browser or camera. Results are saved only for the duration of this demonstration.

## Raspberry Pi 5 trial

Use a compatible USB camera on a Pi with fswebcam, Python and Tesseract installed.
For Raspberry Pi OS install python3-venv, tesseract-ocr, tesseract-ocr-eng and fswebcam
with the OS package manager. Use the same virtual environment steps on the Pi.
The Capture on Pi button controls the camera on the computer running Flask.
Test on the Pi first. For a temporary single-user demonstration on an isolated, trusted
local network use python app.py --lan on the Pi, then open http://PI_ADDRESS:5050/
on the computer, replacing PI_ADDRESS with the local address of the Pi. The prototype
has no sign-in. Do not expose it to the public internet. Stop after testing.

Camera success, focus, physical shutter, the printed enclosure and the full disconnected
network workflow still need device testing. The current shutter is an on-screen control.

## Authorship and sources

The design follows Arihant Ujjwal's Image to Notes plan and earlier SC6 checkpoint.
ChatGPT generated this revised implementation, tests, walkthrough and documentation
with Arihant's project materials and instructions. Review and understand the source,
make your own changes and use the school's attribution rules. The report gives the
technical references and the appendix maps each excerpt to its source file.
