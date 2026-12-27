# The Fieldwork studio handbook

[Read online](https://amarel-taylor-scott.github.io/fieldwork-quadrupeds/outdoors/handbook/) · [Project brief](https://amarel-taylor-scott.github.io/fieldwork-quadrupeds/outdoors/handbook/brief.html) · [Worksheets](worksheets.zip)

The eight chapters use built examples from this repository. Proposed business decisions and examples of buyers are teaching material. No sales or independent use are implied.

Edit a Markdown chapter or the labels in catalog.json. Run the commands below in this directory using Python 3. The builder renders chapter links, shared navigation and the archive of worksheets. The brief page has its own script and styles. Keep the adjacent outdoor folders for local links.

```sh
python3 -m pip install markdown-it-py==3.0.0
python3 build.py
```

[Download the PDF edition](Studio-Handbook.pdf). To refresh the PDF after editing the chapters, run `python3 edition.py` after the HTML build with Playwright, Beautiful Soup 4 and Chrome available. Set the executable location in the print script for your machine. The cover uses the river film poster in the adjacent folder. The PDF uses links to the public pages so it can travel separately.
