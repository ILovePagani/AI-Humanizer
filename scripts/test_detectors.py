#!/usr/bin/env python3
"""
AI Detector Test Harness

Tests text against multiple AI detectors:
- GPTZero (api.gptzero.me)
- Originality.ai (api.originality.ai)
- ZeroGPT (api.zerogpt.com)
- Copyleaks (api.copyleaks.com)
- Sapling (api.sapling.ai)
- Writer.com (api.writer.com)

Requires API keys in .env file:
GPTZERO_API_KEY=
ORIGINALITY_API_KEY=
ZEROGPT_API_KEY=
COPYLEAKS_API_KEY=
COPYLEAKS_EMAIL=
SAPLING_API_KEY=
WRITER_API_KEY=

Usage:
    python scripts/test_detectors.py "text to test"
    python scripts/test_detectors.py --file evals/inputs/essay_1.txt
    python scripts/test_detectors.py --dir evals/inputs --output evals/detector_results.json
"""

import os
import sys
import json
import time
import argparse
from pathlib import Path
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, asdict
from abc import ABC, abstractmethod

try:
    import requests
    from dotenv import load_dotenv
except ImportError:
    print("Installing required packages...")
    import subprocess
    subprocess.check_call([sys.executable, "-m", "pip", "install", "requests", "python-dotenv"])
    import requests
    from dotenv import load_dotenv

load_dotenv()

@dataclass
class DetectorResult:
    detector: str
    score: Optional[float]  # 0-1, higher = more likely AI
    label: Optional[str]    # "AI", "Human", "Mixed", etc.
    confidence: Optional[float]
    raw_response: Dict[str, Any]
    error: Optional[str] = None
    latency_ms: Optional[int] = None

class BaseDetector(ABC):
    """Base class for AI detectors."""

    def __init__(self, name: str):
        self.name = name
        self.api_key = os.getenv(f"{name.upper().replace('.', '_').replace('-', '_')}_API_KEY")

    @abstractmethod
    def detect(self, text: str) -> DetectorResult:
        pass

    def _make_request(self, method: str, url: str, **kwargs) -> requests.Response:
        start = time.time()
        try:
            resp = requests.request(method, url, timeout=30, **kwargs)
            latency = int((time.time() - start) * 1000)
            return resp, latency
        except requests.RequestException as e:
            latency = int((time.time() - start) * 1000)
            raise e


class GPTZeroDetector(BaseDetector):
    """GPTZero API detector."""

    def __init__(self):
        super().__init__("gptzero")
        self.base_url = "https://api.gptzero.me/v2"

    def detect(self, text: str) -> DetectorResult:
        if not self.api_key:
            return DetectorResult(
                detector="GPTZero", score=None, label=None, confidence=None,
                raw_response={}, error="No API key configured"
            )

        headers = {"x-api-key": self.api_key, "Content-Type": "application/json"}
        data = {"document": text, "multilingual": False}

        try:
            resp, latency = self._make_request("POST", f"{self.base_url}/predict/text",
                                               headers=headers, json=data)
            resp.raise_for_status()
            result = resp.json()

            # Parse GPTZero response
            docs = result.get("documents", [])
            if docs:
                doc = docs[0]
                score = doc.get("completely_generated_prob", 0)
                label = "AI" if score > 0.5 else "Human"
                confidence = doc.get("confidence", 0)
            else:
                score = label = confidence = None

            return DetectorResult(
                detector="GPTZero", score=score, label=label, confidence=confidence,
                raw_response=result, latency_ms=latency
            )
        except Exception as e:
            return DetectorResult(
                detector="GPTZero", score=None, label=None, confidence=None,
                raw_response={}, error=str(e), latency_ms=latency if 'latency' in locals() else None
            )


class OriginalityDetector(BaseDetector):
    """Originality.ai API detector."""

    def __init__(self):
        super().__init__("originality")
        self.base_url = "https://api.originality.ai/api/v1"

    def detect(self, text: str) -> DetectorResult:
        if not self.api_key:
            return DetectorResult(
                detector="Originality.ai", score=None, label=None, confidence=None,
                raw_response={}, error="No API key configured"
            )

        headers = {"X-OAI-API-KEY": self.api_key, "Content-Type": "application/json"}
        data = {"content": text, "title": "Eval Text", "aiModelVersion": "standard"}

        try:
            resp, latency = self._make_request("POST", f"{self.base_url}/scan/ai",
                                               headers=headers, json=data)
            resp.raise_for_status()
            result = resp.json()

            score = result.get("score", 0) / 100  # Convert to 0-1
            label = "AI" if score > 0.5 else "Human"
            confidence = result.get("confidence", 0)

            return DetectorResult(
                detector="Originality.ai", score=score, label=label, confidence=confidence,
                raw_response=result, latency_ms=latency
            )
        except Exception as e:
            return DetectorResult(
                detector="Originality.ai", score=None, label=None, confidence=None,
                raw_response={}, error=str(e), latency_ms=latency if 'latency' in locals() else None
            )


class ZeroGPTDetector(BaseDetector):
    """ZeroGPT API detector."""

    def __init__(self):
        super().__init__("zerogpt")
        self.base_url = "https://api.zerogpt.com/api"

    def detect(self, text: str) -> DetectorResult:
        if not self.api_key:
            return DetectorResult(
                detector="ZeroGPT", score=None, label=None, confidence=None,
                raw_response={}, error="No API key configured"
            )

        headers = {"ApiKey": self.api_key, "Content-Type": "application/json"}
        data = {"input_text": text}

        try:
            resp, latency = self._make_request("POST", f"{self.base_url}/detect/detectText",
                                               headers=headers, json=data)
            resp.raise_for_status()
            result = resp.json()

            data = result.get("data", {})
            score = data.get("fakePercentage", 0) / 100
            label = "AI" if score > 0.5 else "Human"
            confidence = data.get("confidence", 0)

            return DetectorResult(
                detector="ZeroGPT", score=score, label=label, confidence=confidence,
                raw_response=result, latency_ms=latency
            )
        except Exception as e:
            return DetectorResult(
                detector="ZeroGPT", score=None, label=None, confidence=None,
                raw_response={}, error=str(e), latency_ms=latency if 'latency' in locals() else None
            )


class CopyleaksDetector(BaseDetector):
    """Copyleaks API detector."""

    def __init__(self):
        super().__init__("copyleaks")
        self.base_url = "https://api.copyleaks.com"
        self.email = os.getenv("COPYLEAKS_EMAIL")
        self._token = None
        self._token_expiry = 0

    def _get_token(self) -> Optional[str]:
        if self._token and time.time() < self._token_expiry:
            return self._token

        if not self.api_key or not self.email:
            return None

        try:
            resp = requests.post(f"{self.base_url}/v3/account/login/api",
                               json={"email": self.email, "key": self.api_key}, timeout=30)
            resp.raise_for_status()
            data = resp.json()
            self._token = data.get("access_token")
            self._token_expiry = time.time() + 3600  # 1 hour
            return self._token
        except Exception:
            return None

    def detect(self, text: str) -> DetectorResult:
        token = self._get_token()
        if not token:
            return DetectorResult(
                detector="Copyleaks", score=None, label=None, confidence=None,
                raw_response={}, error="No API key/email configured or auth failed"
            )

        headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
        scan_id = f"eval_{int(time.time() * 1000)}"
        data = {
            "base64": False,
            "filename": f"{scan_id}.txt",
            "text": text,
            "properties": {"sandbox": True}
        }

        try:
            # Submit scan
            resp, latency = self._make_request("POST", f"{self.base_url}/v3/scans/submit/file/{scan_id}",
                                               headers=headers, json=data)
            resp.raise_for_status()

            # Poll for results
            for _ in range(10):
                time.sleep(2)
                resp = requests.get(f"{self.base_url}/v3/scans/{scan_id}/status",
                                  headers=headers, timeout=30)
                if resp.json().get("status") == "Completed":
                    break

            # Get results
            resp = requests.get(f"{self.base_url}/v3/scans/{scan_id}/results",
                              headers=headers, timeout=30)
            resp.raise_for_status()
            result = resp.json()

            # Parse AI detection results
            ai_results = result.get("results", {}).get("ai", {})
            score = ai_results.get("score", 0)
            label = "AI" if score > 0.5 else "Human"
            confidence = ai_results.get("confidence", 0)

            return DetectorResult(
                detector="Copyleaks", score=score, label=label, confidence=confidence,
                raw_response=result, latency_ms=latency
            )
        except Exception as e:
            return DetectorResult(
                detector="Copyleaks", score=None, label=None, confidence=None,
                raw_response={}, error=str(e), latency_ms=latency if 'latency' in locals() else None
            )


class SaplingDetector(BaseDetector):
    """Sapling AI detector."""

    def __init__(self):
        super().__init__("sapling")
        self.base_url = "https://api.sapling.ai/api/v1"

    def detect(self, text: str) -> DetectorResult:
        if not self.api_key:
            return DetectorResult(
                detector="Sapling", score=None, label=None, confidence=None,
                raw_response={}, error="No API key configured"
            )

        headers = {"Content-Type": "application/json"}
        data = {"key": self.api_key, "text": text}

        try:
            resp, latency = self._make_request("POST", f"{self.base_url}/aidetect",
                                               headers=headers, json=data)
            resp.raise_for_status()
            result = resp.json()

            score = result.get("score", 0)
            label = "AI" if score > 0.5 else "Human"
            confidence = result.get("sentence_scores", [{}])[0].get("score", 0) if result.get("sentence_scores") else 0

            return DetectorResult(
                detector="Sapling", score=score, label=label, confidence=confidence,
                raw_response=result, latency_ms=latency
            )
        except Exception as e:
            return DetectorResult(
                detector="Sapling", score=None, label=None, confidence=None,
                raw_response={}, error=str(e), latency_ms=latency if 'latency' in locals() else None
            )


class WriterDetector(BaseDetector):
    """Writer.com AI detector."""

    def __init__(self):
        super().__init__("writer")
        self.base_url = "https://api.writer.com/v1"

    def detect(self, text: str) -> DetectorResult:
        if not self.api_key:
            return DetectorResult(
                detector="Writer.com", score=None, label=None, confidence=None,
                raw_response={}, error="No API key configured"
            )

        headers = {"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"}
        data = {"text": text}

        try:
            resp, latency = self._make_request("POST", f"{self.base_url}/ai-detection",
                                               headers=headers, json=data)
            resp.raise_for_status()
            result = resp.json()

            score = result.get("ai_probability", 0)
            label = "AI" if score > 0.5 else "Human"
            confidence = result.get("confidence", 0)

            return DetectorResult(
                detector="Writer.com", score=score, label=label, confidence=confidence,
                raw_response=result, latency_ms=latency
            )
        except Exception as e:
            return DetectorResult(
                detector="Writer.com", score=None, label=None, confidence=None,
                raw_response={}, error=str(e), latency_ms=latency if 'latency' in locals() else None
            )


# Registry of all detectors
DETECTORS = {
    "gptzero": GPTZeroDetector,
    "originality": OriginalityDetector,
    "zerogpt": ZeroGPTDetector,
    "copyleaks": CopyleaksDetector,
    "sapling": SaplingDetector,
    "writer": WriterDetector,
}


def get_available_detectors() -> List[str]:
    """Return list of detectors with configured API keys."""
    available = []
    for name, cls in DETECTORS.items():
        detector = cls()
        if detector.api_key or (name == "copyleaks" and detector.email):
            available.append(name)
    return available


def run_all_detectors(text: str, detector_names: Optional[List[str]] = None) -> List[DetectorResult]:
    """Run all available detectors on text."""
    if detector_names is None:
        detector_names = get_available_detectors()

    results = []
    for name in detector_names:
        if name not in DETECTORS:
            print(f"Unknown detector: {name}")
            continue

        print(f"Running {name}...")
        detector = DETECTORS[name]()
        result = detector.detect(text)
        results.append(result)

        if result.error:
            print(f"  Error: {result.error}")
        else:
            print(f"  Score: {result.score:.3f} ({result.label})")

        time.sleep(1)  # Rate limiting

    return results


def main():
    parser = argparse.ArgumentParser(description="Test text against AI detectors")
    parser.add_argument("text", nargs="?", help="Text to test (or use --file/--dir)")
    parser.add_argument("--file", "-f", help="Input file path")
    parser.add_argument("--dir", "-d", help="Input directory (process all .txt files)")
    parser.add_argument("--output", "-o", help="Output JSON file")
    parser.add_argument("--detectors", help="Comma-separated list of detectors to use")
    parser.add_argument("--list", action="store_true", help="List available detectors")

    args = parser.parse_args()

    if args.list:
        available = get_available_detectors()
        print("Available detectors (with API keys configured):")
        for d in available:
            print(f"  - {d}")
        print("\nAll supported detectors:")
        for d in DETECTORS.keys():
            status = "[OK]" if d in available else "[MISSING] (no API key)"
            print(f"  - {d} {status}")
        return

    detector_names = args.detectors.split(",") if args.detectors else None

    # Collect texts to test
    texts = {}

    if args.text:
        texts["input_text"] = args.text
    elif args.file:
        path = Path(args.file)
        texts[path.stem] = path.read_text(encoding="utf-8")
    elif args.dir:
        dir_path = Path(args.dir)
        for f in sorted(dir_path.glob("*.txt")):
            texts[f.stem] = f.read_text(encoding="utf-8")
    else:
        parser.print_help()
        return

    # Run detectors on all texts
    all_results = {}
    for name, text in texts.items():
        print(f"\n{'='*60}")
        print(f"Testing: {name}")
        print(f"{'='*60}")
        results = run_all_detectors(text, detector_names)
        all_results[name] = [asdict(r) for r in results]

    # Output results
    output_data = {
        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
        "results": all_results
    }

    if args.output:
        output_path = Path(args.output)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(json.dumps(output_data, indent=2))
        print(f"\nResults saved to {args.output}")
    else:
        print(json.dumps(output_data, indent=2))


if __name__ == "__main__":
    main()