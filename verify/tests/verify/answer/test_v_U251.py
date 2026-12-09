"""V U251 (backlog 3027): a single Latin word in a Russian phrase is read with the Russian voice (Irina), not the English one (Zira).

Acceptance:
- a single Latin word inside a Russian phrase stays a Russian-voice SSML section (no xml:lang="en-US" span);
- the English voice is still used for genuinely English text.
"""
from echo_sync.sapi_worker import lang_ssml


def test_single_latin_word_in_russian_phrase_is_russian_voice():
    """U251: «Ваша salary.» is a Russian phrase — no en-US Zira span should be produced."""
    ssml = lang_ssml("Ваша salary.")
    assert ssml is None or 'xml:lang="en-US"' not in ssml, f"U251: single Latin word got en-US voice: {ssml!r}"


def test_genuinely_english_text_still_gets_en_us_voice():
    """Sanity: a real English phrase still receives the en-US Zira span."""
    ssml = lang_ssml("Your salary is ready.")
    assert ssml is not None and 'xml:lang="en-US"' in ssml, f"U251: English text lost en-US voice: {ssml!r}"
