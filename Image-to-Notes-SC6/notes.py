import re

COMMON = {
    "a", "an", "and", "are", "as", "at", "be", "by", "for", "from",
    "in", "is", "it", "of", "on", "or", "that", "the", "to", "with",
}


def words_in(text):
    return re.findall(r"[a-z0-9]+", text.lower())


def split_sentences(text):
    one_line = " ".join(text.split())
    pieces = re.split(r"(?<=[.!?])\s+", one_line)
    return [piece for piece in pieces if words_in(piece)]


def rank_sentences(sentences, requested_count):
    """Take retained sentences in source order and return scores and note IDs."""
    word_lists = []
    frequencies = {}
    for sentence in sentences:
        words = [word for word in words_in(sentence["text"]) if word not in COMMON]
        word_lists.append(words)
        for word in words:
            frequencies[word] = frequencies.get(word, 0) + 1

    totals = []
    lengths = []
    scores_to_save = []
    for sentence, words in zip(sentences, word_lists):
        total = sum(frequencies[word] for word in words)
        length = max(1, len(words))
        totals.append(total)
        lengths.append(length)
        scores_to_save.append((total / length, sentence["sentence_id"]))

    count = min(requested_count, len(sentences))
    if count == len(sentences):
        return scores_to_save, [sentence["sentence_id"] for sentence in sentences]

    selected_positions = set()
    for _ in range(count):
        best = None
        for position in range(len(sentences)):
            if position in selected_positions:
                continue
            # Compare fractions exactly. A tie keeps the earlier source position.
            if best is None or totals[position] * lengths[best] > totals[best] * lengths[position]:
                best = position
        selected_positions.add(best)

    # Walk the original list again so note order follows the handouts.
    note_ids = [
        sentence["sentence_id"] for position, sentence in enumerate(sentences)
        if position in selected_positions
    ]
    return scores_to_save, note_ids
