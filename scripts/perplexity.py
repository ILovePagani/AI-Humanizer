#!/usr/bin/env python3
"""
Perplexity and burstiness measurement for AI detector alignment.
Uses a small LM (GPT-2 via transformers) to compute per-sentence perplexity.
"""
import sys
import json
import math
import statistics as st
from pathlib import Path

# Optional: transformers for GPT-2 perplexity
try:
    import torch
    from transformers import GPT2LMHeadModel, GPT2TokenizerFast
    TRANSFORMERS_AVAILABLE = True
except ImportError:
    TRANSFORMERS_AVAILABLE = False

# Fallback: simple heuristic perplexity (no external deps)
def heuristic_perplexity(text):
    """
    Heuristic perplexity estimate based on:
    - Word rarity (using frequency bands)
    - Sentence structure complexity
    - Repetition penalties
    Returns value in range ~15-120 (typical GPT-2 perplexity range)
    Lower = more predictable (AI-like), Higher = less predictable (human-like)
    """
    words = [w.strip(".,!?;:\"'()[]{}").lower() for w in text.split() if w.strip()]
    if not words:
        return 50.0

    # Common English word frequency bands (rough, based on general corpus)
    very_common = {"the", "be", "to", "of", "and", "a", "in", "that", "have", "i",
                   "it", "for", "not", "on", "with", "he", "as", "you", "do", "at",
                   "this", "but", "his", "by", "from", "they", "we", "say", "her", "she",
                   "or", "an", "will", "my", "one", "all", "would", "there", "their", "what",
                   "so", "up", "out", "if", "about", "who", "get", "which", "go", "me",
                   "is", "was", "are", "been", "has", "had", "were", "am", "being"}

    common = {"when", "make", "can", "like", "time", "no", "just", "him", "know", "take",
              "people", "into", "year", "your", "good", "some", "could", "them", "see", "other",
              "than", "then", "now", "look", "only", "come", "its", "over", "think", "also",
              "back", "after", "use", "two", "how", "our", "work", "first", "well", "way",
              "even", "new", "want", "because", "any", "these", "give", "day", "most", "us",
              "said", "say", "says", "see", "saw", "seen", "think", "thought", "know", "knew", "known"}

    # Score each word: lower = more predictable
    scores = []
    for w in words:
        if w in very_common:
            scores.append(1.0)
        elif w in common:
            scores.append(2.5)
        elif len(w) <= 3:
            scores.append(3.5)
        elif len(w) <= 6:
            scores.append(5.0)
        else:
            scores.append(7.0)

    # Average word-level surprise
    avg_surprise = sum(scores) / len(scores)

    # Sentence structure factor
    sentences = [s for s in text.replace('!', '.').replace('?', '.').split('.') if s.strip()]
    avg_sent_len = len(words) / max(len(sentences), 1)
    if avg_sent_len > 25:
        avg_surprise *= 0.85
    elif avg_sent_len < 8:
        avg_surprise *= 1.15

    # Repetition factor
    unique_ratio = len(set(words)) / len(words)
    avg_surprise *= (1.5 - 0.5 * unique_ratio)  # More unique = higher perplexity

    # Map to perplexity range (typical GPT-2: 20-100 for natural text, 10-30 for AI)
    perplexity = avg_surprise * 8  # Scale factor

    return max(15.0, min(120.0, perplexity))


class PerplexityScorer:
    def __init__(self, model_name="gpt2"):
        self.model_name = model_name
        self.model = None
        self.tokenizer = None
        self._load_model()

    def _load_model(self):
        if not TRANSFORMERS_AVAILABLE:
            print("transformers not available, using heuristic", file=sys.stderr)
            return
        try:
            self.tokenizer = GPT2TokenizerFast.from_pretrained(self.model_name)
            self.model = GPT2LMHeadModel.from_pretrained(self.model_name)
            self.model.eval()
            if torch.cuda.is_available():
                self.model.cuda()
        except Exception as e:
            print(f"Failed to load {self.model_name}: {e}", file=sys.stderr)
            self.model = None
            self.tokenizer = None

    def sentence_perplexity(self, sentence):
        """Compute perplexity for a single sentence."""
        if self.model is None or self.tokenizer is None:
            return heuristic_perplexity(sentence)

        try:
            enc = self.tokenizer(sentence, return_tensors="pt", truncation=True, max_length=512)
            if torch.cuda.is_available():
                enc = {k: v.cuda() for k, v in enc.items()}
            with torch.no_grad():
                outputs = self.model(**enc, labels=enc["input_ids"])
                loss = outputs.loss
                ppl = math.exp(loss.item())
            return ppl
        except Exception:
            return heuristic_perplexity(sentence)

    def text_perplexity_stats(self, text):
        """Compute perplexity statistics across sentences."""
        # Simple sentence splitting
        sentences = [s.strip() for s in text.replace('!', '.').replace('?', '.').split('.') if s.strip()]
        if not sentences:
            return {}

        ppls = [self.sentence_perplexity(s) for s in sentences]

        return {
            "per_sentence": ppls,
            "mean": st.mean(ppls),
            "stdev": st.stdev(ppls) if len(ppls) > 1 else 0.0,
            "cv": st.stdev(ppls) / st.mean(ppls) if len(ppls) > 1 and st.mean(ppls) > 0 else 0.0,
            "min": min(ppls),
            "max": max(ppls),
            "burstiness": st.stdev(ppls) if len(ppls) > 1 else 0.0,  # Burstiness = perplexity variance
        }


def compute_burstiness(text, scorer=None):
    """Main entry: compute burstiness (perplexity variance) for text."""
    if scorer is None:
        scorer = PerplexityScorer()
    return scorer.text_perplexity_stats(text)


def main():
    import argparse
    parser = argparse.ArgumentParser(description="Compute perplexity and burstiness")
    parser.add_argument("input", help="Input file or '-' for stdin")
    parser.add_argument("--json", action="store_true", help="Output JSON")
    args = parser.parse_args()

    if args.input == "-":
        text = sys.stdin.read()
    else:
        text = Path(args.input).read_text(encoding="utf-8")

    scorer = PerplexityScorer()
    stats = scorer.text_perplexity_stats(text)

    if args.json:
        print(json.dumps(stats, indent=2))
    else:
        print(f"Sentences: {len(stats.get('per_sentence', []))}")
        print(f"Mean perplexity: {stats.get('mean', 0):.1f}")
        print(f"Perplexity stdev: {stats.get('stdev', 0):.1f}")
        print(f"Perplexity CV (burstiness): {stats.get('cv', 0):.3f}")
        print(f"Min/Max: {stats.get('min', 0):.1f} / {stats.get('max', 0):.1f}")


if __name__ == "__main__":
    main()