# Research scripts

`analyze.py` compares human and ChatGPT essays on about 25 style features and writes two CSVs.

Fetch the data first (it is not committed):

    git clone --depth 1 https://github.com/sherbold/chatgpt-student-essay-study research/data/chatgpt-student-essay-study
    pip install nltk pandas numpy scipy
    python -c "import nltk; nltk.download('brown', download_dir='research/nltk_data'); nltk.download('punkt_tab', download_dir='research/nltk_data')"
    python research/analyze.py

Run it from the repo root. Do not commit copyrighted essay text (College Board, BU, collegeboundreview). Keep only code, numbers, and short notes.
