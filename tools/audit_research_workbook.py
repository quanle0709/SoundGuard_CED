"""Recompute report aggregates without exporting participant rows or comments."""
import argparse
import csv
import hashlib
import statistics
from pathlib import Path

import openpyxl


def aggregate(path):
    workbook = openpyxl.load_workbook(path, data_only=False)
    if len(workbook.worksheets) != 4:
        raise ValueError("Expected the four-sheet research workbook")
    if any(c.data_type == "f" for s in workbook for row in s for c in row):
        raise ValueError("Unexpected formulas: audit formula/cached values separately")
    scores = list(workbook.worksheets[0].values)[1:]
    survey = list(workbook.worksheets[2].values)[1:]
    if len(scores) != 30 or len(survey) != 15:
        raise ValueError("Unexpected sample counts; do not silently reuse report statistics")
    for rows in (scores, survey):
        if len({r[0] for r in rows}) != len(rows):
            raise ValueError("Duplicate participant codes")
    for row in scores:
        for column, maximum in ((4, 20), (5, 10), (6, 20), (7, 10)):
            if type(row[column]) is not int or not 0 <= row[column] <= maximum:
                raise ValueError("Missing or out-of-range score")
    for row in survey:
        if any(type(x) is not int or not 1 <= x <= 5 for x in row[1:5]):
            raise ValueError("Missing or out-of-range survey rating")
    output = []

    def add(metric, value, unit, denominator, context):
        output.append((metric, value, unit, denominator, context))

    for column, name, total in ((4, "words_without", 600), (5, "sentences_without", 300),
                                (6, "words_with", 600), (7, "sentences_with", 300)):
        add(name, sum(r[column] for r in scores), "correct_items", total, "30 paired participants")
    before = [50 * (r[4] / 20 + r[5] / 10) for r in scores]
    after = [50 * (r[6] / 20 + r[7] / 10) for r in scores]
    differences = [b - a for a, b in zip(before, after)]
    mean = statistics.mean(differences)
    # Two-sided 95% Student t quantile for df=29, fixed for this report's N=30.
    half_width = 2.045229642132703 * statistics.stdev(differences) / 30 ** 0.5
    for name, value, unit in (("composite_without", statistics.mean(before), "percent"),
                              ("composite_with", statistics.mean(after), "percent"),
                              ("paired_gain", mean, "percentage_points"),
                              ("paired_gain_ci95_lower", mean-half_width, "percentage_points"),
                              ("paired_gain_ci95_upper", mean+half_width, "percentage_points")):
        add(name, value, unit, 30, "Equal weighting of word and sentence percentages")
    for column, name in enumerate(("comfort", "text_clarity", "caption_speed", "label_clarity"), 1):
        add(name+"_mean", statistics.mean(r[column] for r in survey), "rating_1_to_5", 15, "Survey respondents")
        add(name+"_rated_4_or_5", sum(r[column] >= 4 for r in survey), "respondents", 15, "Survey respondents")
    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workbook", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    rows = aggregate(args.workbook)
    with args.output.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(("metric", "value", "unit", "denominator", "context"))
        writer.writerows(rows)
    print("Source SHA-256:", hashlib.sha256(args.workbook.read_bytes()).hexdigest())
    print("Exported aggregate rows:", len(rows))
