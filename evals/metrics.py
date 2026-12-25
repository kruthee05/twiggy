import csv
import json
from typing import List, Dict, Any

class EvalMetrics:
    def __init__(self):
        self.total_tests = 0
        self.successful_tests = 0
        self.failed_tests = 0
        self.constraint_violations = 0
        self.total_tool_calls = 0
        self.total_latency_ms = 0.0
        self.results = []

    def record_test(
        self,
        intent_id: int,
        intent_text: str,
        profile: dict,
        expected: dict,
        success: bool,
        violations: List[str],
        tool_calls: List[dict],
        latency_ms: float,
        response_text: str
    ):
        self.total_tests += 1
        if success:
            self.successful_tests += 1
        else:
            self.failed_tests += 1

        self.constraint_violations += len(violations)
        self.total_tool_calls += len(tool_calls)
        self.total_latency_ms += latency_ms

        res = {
            "intent_id": intent_id,
            "text": intent_text,
            "profile": profile,
            "expected": expected,
            "success": success,
            "violations": violations,
            "tool_calls_count": len(tool_calls),
            "tool_calls": tool_calls,
            "latency_ms": round(latency_ms, 2),
            "response_text": response_text
        }
        self.results.append(res)

    def generate_summary(self) -> Dict[str, Any]:
        task_success_rate = (self.successful_tests / self.total_tests * 100.0) if self.total_tests > 0 else 0.0
        avg_tool_calls = (self.total_tool_calls / self.total_tests) if self.total_tests > 0 else 0.0
        avg_latency = (self.total_latency_ms / self.total_tests) if self.total_tests > 0 else 0.0

        return {
            "total_tests": self.total_tests,
            "successful_tests": self.successful_tests,
            "failed_tests": self.failed_tests,
            "task_success_rate_percent": round(task_success_rate, 2),
            "constraint_violations": self.constraint_violations,
            "avg_tool_calls": round(avg_tool_calls, 2),
            "avg_latency_ms": round(avg_latency, 2),
            "total_latency_ms": round(self.total_latency_ms, 2)
        }

    def save_json(self, filepath: str):
        data = {
            "summary": self.generate_summary(),
            "results": self.results
        }
        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)

    def save_csv(self, filepath: str):
        if not self.results:
            return
        fieldnames = ["intent_id", "text", "success", "violations", "tool_calls_count", "latency_ms", "response_text"]
        with open(filepath, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            for r in self.results:
                writer.writerow({
                    "intent_id": r["intent_id"],
                    "text": r["text"],
                    "success": r["success"],
                    "violations": "; ".join(r["violations"]),
                    "tool_calls_count": r["tool_calls_count"],
                    "latency_ms": r["latency_ms"],
                    "response_text": r["response_text"].replace("\n", " ")
                })
