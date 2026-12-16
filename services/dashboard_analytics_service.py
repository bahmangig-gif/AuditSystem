"""Pure, read-only aggregations for the management dashboard charts."""


from core.text_normalization import normalize_persian_text


class DashboardAnalyticsService:
    COLORS = ("#28745C", "#4F81BD", "#B7791F", "#8A6BB1", "#647C9A", "#B5474A")

    @staticmethod
    def _normalize(value):
        return normalize_persian_text(value, lowercase=False)

    @classmethod
    def risk_distribution(cls, risk_rows=(), threshold=15):
        """Group valid 1..25 risk scores into low, medium and high bands."""
        try:
            threshold = int(threshold)
        except (TypeError, ValueError):
            threshold = 15
        threshold = max(1, min(25, threshold))
        counts = {"پایین": 0, "متوسط": 0, "بالا": 0}
        valid_scores = 0
        for row in risk_rows:
            try:
                score = int(row[1])
            except (TypeError, ValueError, IndexError):
                continue
            if not 1 <= score <= 25:
                continue
            valid_scores += 1
            if score >= threshold:
                counts["بالا"] += 1
            elif score <= 8:
                counts["پایین"] += 1
            else:
                counts["متوسط"] += 1
        if not valid_scores:
            return []
        return [(label, count, color) for (label, count), color in
                zip(counts.items(), ("#28745C", "#B7791F", "#B5474A"))]

    @classmethod
    def status_distribution(cls, rows=()):
        counts = {}
        for row in rows:
            try:
                label = cls._normalize(row[0]) or "بدون وضعیت"
                count = int(row[1])
            except (TypeError, ValueError, IndexError):
                continue
            counts[label] = counts.get(label, 0) + max(0, count)
        ordered = sorted(counts.items(), key=lambda item: (-item[1], item[0]))
        return [(label, count, cls.COLORS[index % len(cls.COLORS)])
                for index, (label, count) in enumerate(ordered)]

    @classmethod
    def severity_distribution(cls, rows=()):
        counts = {}
        for row in rows:
            try:
                label = cls._normalize(row[0]) or "نامشخص"
                count = int(row[1])
            except (TypeError, ValueError, IndexError):
                continue
            counts[label] = counts.get(label, 0) + max(0, count)
        priority = {"بااهمیت": 0, "اساسی": 1, "زیاد": 2, "متوسط": 3, "کم": 4}
        ordered = sorted(counts.items(), key=lambda item: (priority.get(item[0], 10), -item[1], item[0]))
        return [(label, count, cls.COLORS[index % len(cls.COLORS)])
                for index, (label, count) in enumerate(ordered)]
