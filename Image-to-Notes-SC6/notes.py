import re

COMMON = set("a an and are as at be by for from in is it of on or that the to with".split())


def words_in(text):
    return re.findall(r"[a-z0-9]+", text.lower())


def split_sentences(text):
    line = " ".join(text.split())
    sentences = []
    for piece in re.split(r"(?<=[.!?])\s+", line):
        if not words_in(piece):
            continue
        if sentences and sentences[-1].lower().split()[-1] == "fig." and piece[0].isdigit():
            sentences[-1] += " " + piece
        else:
            sentences.append(piece)
    return sentences


def find_pairs(rows):
    groups = []
    for row in rows:
        groups.append(set(words_in(row["text"])))
    pairs = []
    for i in range(len(rows)):
        for j in range(i + 1, len(rows)):
            shared = len(groups[i] & groups[j])
            total = len(groups[i] | groups[j])
            if total > 0 and 5 * shared >= 4 * total:
                pairs.append((rows[i], rows[j], shared, total))
    return pairs


def rank_sentences(rows, count):
    frequencies = {}
    lists = []
    for row in rows:
        words = []
        for word in words_in(row["text"]):
            if word not in COMMON:
                words.append(word)
                frequencies[word] = frequencies.get(word, 0) + 1
        lists.append(words)

    totals = []
    lengths = []
    scores = []
    for i in range(len(rows)):
        total = 0
        for word in lists[i]:
            total += frequencies[word]
        length = max(1, len(lists[i]))
        totals.append(total)
        lengths.append(length)
        scores.append((total / length, rows[i]["id"]))

    if count >= len(rows):
        return scores, [row["id"] for row in rows]

    selected = set()
    for turn in range(count):
        best = None
        for i in range(len(rows)):
            if i in selected:
                continue
            if best is None or totals[i] * lengths[best] > totals[best] * lengths[i]:
                best = i
        selected.add(best)

    winners = []
    for i in range(len(rows)):
        if i in selected:
            winners.append(rows[i]["id"])
    return scores, winners
