# PawPost

Give a friend a digital portrait and dedicate a simulated gift to an animal rescue. Built by Dot Programmers for [AI Fur Good](https://www.kaggle.com/competitions/petfinder-ai-fur-good).

## Try it

Download `index.html` and open it in a modern browser. All styles, code and the original Pip illustration are included. Alternatively serve this directory with `python -m http.server 8000 --bind 127.0.0.1` and open http://127.0.0.1:8000.

Choose a JPG, PNG or WebP up to 8 MB, 32 megapixels and at least 32 pixels on each side, or keep Pip. Reframe the crop, compare the four previews, choose a fictional cause, simulate a gift and save a PNG. Photo processing runs locally. There is no donation processor, beneficiary account, tracking script or public donation total. The card is never a payment receipt.

## How it works

The browser fits eight colors to a lattice sample from a 96 × 96 crop. Classic starts from median cut. Focus compares two initializations and gives the central disk twice the weight. Test pixels and ground-truth foreground masks are excluded from fitting.

[Run the analysis on Kaggle](https://www.kaggle.com/code/dotprogrammers/pawpost-ai-fur-good-portrait-validation). The notebook includes data retrieval, evaluation and the illustrative cost model. On 199 scorable pets in a second set of 200 photographs, mean foreground color error fell from 12.07 to 11.39. This measures color reconstruction only. Consumer preference and fundraising impact are unmeasured.

## Checks

- With the app open, run the contents of `browser-test.js` in a local browser console to exercise crop, invalid input, recovery, simulated checkout and PNG creation. This test resets the sample form.
- Run `python sandbox_test.py` using Python 3.12 in this directory. This independent simulation tests signed events, order matching, concurrency, rate limits and full refunds using a temporary database. It does not connect to the web app or any real provider. No signing secret is shipped.

## Credits and license

Software under Apache-2.0. Written documentation under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The original Pip illustration is included in the application under Apache-2.0. No dataset images are included. Evaluation uses [Oxford-IIIT Pet](https://www.robots.ox.ac.uk/~vgg/data/pets/), Parkhi, Vedaldi, Zisserman and Jawahar, CVPR 2012, via the [timm mirror](https://huggingface.co/datasets/timm/oxford-iiit-pet). Images are cropped and resized for evaluation. Original owners retain their rights.
