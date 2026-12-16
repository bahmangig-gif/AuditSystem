"""Read-only traceability analysis across audit risks, work and evidence.

The service identifies missing or inconsistent links. It never creates findings,
changes risk scores, alters approvals, or concludes on the audit opinion.
"""

import json


class AuditTraceabilityService:
    PRIORITY_ORDER = {"فوری": 0, "بالا": 1, "متوسط": 2, "عادی": 3}
    EXCEPTION_RESULTS = {"مغایرت", "عدم انطباق", "نیازمند بررسی"}

    @staticmethod
    def _int(value, default=0):
        try:
            return int(value)
        except (TypeError, ValueError):
            return default

    @staticmethod
    def _assertions(raw):
        if isinstance(raw, (list, tuple)):
            values = raw
        else:
            try:
                values = json.loads(raw or "[]")
            except (TypeError, ValueError):
                values = []
        if not isinstance(values, (list, tuple)):
            return []
        return list(dict.fromkeys(str(value).strip() for value in values if str(value).strip()))

    @staticmethod
    def _has_path(value):
        return bool(str(value or "").strip())

    def build_report(self, data, *, high_risk_threshold=16):
        if not isinstance(data, dict):
            raise ValueError("اطلاعات ردیابی حسابرسی معتبر نیست.")
        try:
            threshold = int(high_risk_threshold)
        except (TypeError, ValueError):
            raise ValueError("آستانه ریسک باید عدد صحیح بین ۱ تا ۲۵ باشد.")
        if not 1 <= threshold <= 25:
            raise ValueError("آستانه ریسک باید عدد صحیح بین ۱ تا ۲۵ باشد.")

        risks = list(data.get("risks", ()))
        workpapers = list(data.get("workpapers", ()))
        programs = list(data.get("programs", ()))
        tests = list(data.get("tests", ()))
        samples = list(data.get("samples", ()))
        findings = list(data.get("findings", ()))
        finding_evidence = list(data.get("finding_evidence", ()))
        document_links = list(data.get("document_links", ()))

        programs_by_id = {row.get("id"): row for row in programs}
        tests_by_program = {}
        tests_by_id = {row.get("id"): row for row in tests}
        samples_by_test = {}
        evidence_by_finding = {}
        documents_by_relation = {}
        for row in tests:
            tests_by_program.setdefault(row.get("program_id"), []).append(row)
        for row in samples:
            samples_by_test.setdefault(row.get("test_id"), []).append(row)
        for row in finding_evidence:
            evidence_by_finding.setdefault(row.get("finding_id"), []).append(row)
        for row in document_links:
            key = (row.get("relation_type"), row.get("relation_id"))
            documents_by_relation.setdefault(key, []).append(row)

        # Validate document links against the project-scoped records loaded by
        # the repository. Unknown relation types are reported, not silently
        # counted as coverage for an unrelated entity.
        relation_targets = {
            "risk": {row.get("id") for row in risks},
            "workpaper": {row.get("id") for row in workpapers},
            "finding": {row.get("id") for row in findings},
            "audit_test": {row.get("id") for row in tests},
            "audit_program": {row.get("id") for row in programs},
            "sample": {row.get("id") for row in samples},
        }

        issues = []

        def issue(priority, entity_type, entity_id, title, problem, recommendation):
            issues.append({
                "priority": priority,
                "entity_type": entity_type,
                "entity_id": entity_id,
                "title": str(title or "بدون عنوان"),
                "problem": problem,
                "recommendation": recommendation,
            })

        for link in document_links:
            relation_type = link.get("relation_type")
            relation_id = link.get("relation_id")
            if relation_type not in relation_targets:
                issue("متوسط", "ارتباط سند", link.get("link_id"), link.get("document_title"),
                      "نوع ارتباط سند در گزارش ردیابی شناخته‌شده نیست.",
                      "نوع ارتباط را در مرکز اسناد بررسی کنید؛ پیوند ناشناخته به‌عنوان پوشش معتبر شمرده نمی‌شود.")
            elif relation_id not in relation_targets[relation_type]:
                issue("بالا", "ارتباط سند", link.get("link_id"), link.get("document_title"),
                      "رکورد مقصد ارتباط سند در پرونده جاری پیدا نشد.",
                      "شناسه مقصد و تعلق آن به همین پرونده را بررسی کنید؛ سند را بدون بررسی حذف نکنید.")

        # Risk-to-program coverage and program-to-test coverage.
        risk_ids_with_programs = set()
        risk_ids_with_tests = set()
        valid_risk_ids = {row.get("id") for row in risks}
        # Link integrity checks: a non-empty foreign key is not enough; its
        # target must exist in the same project.
        for program in programs:
            risk_id = program.get("risk_id")
            if risk_id:
                if program.get("linked_risk_id") is False or (valid_risk_ids and risk_id not in valid_risk_ids):
                    issue("بالا", "برنامه", program.get("id"), program.get("title"),
                          "برنامه به شناسه ریسکی اشاره می‌کند که در همین پرونده پیدا نشد.",
                          "ریسک مقصد را بررسی و پیوند برنامه را اصلاح کنید؛ شناسه نامعتبر را بدون بررسی حذف نکنید.")
                else:
                    risk_ids_with_programs.add(risk_id)
            if program.get("workpaper_id") and "linked_workpaper_id" in program and program.get("linked_workpaper_id") is None:
                issue("بالا", "برنامه", program.get("id"), program.get("title"),
                      "کاربرگ معرفی‌شده در برنامه در همین پرونده پیدا نشد.",
                      "شناسه کاربرگ و تعلق آن به پرونده جاری را بررسی کنید.")
            attached = tests_by_program.get(program.get("id"), [])
            if not attached:
                issue("متوسط", "برنامه", program.get("id"), program.get("title"),
                      "برای برنامه حسابرسی هنوز آزمونی ثبت نشده است.",
                      "آزمون‌های لازم را بر اساس هدف برنامه و ریسک مرتبط طراحی و ثبت کنید.")
            if not risk_id:
                issue("متوسط", "برنامه", program.get("id"), program.get("title"),
                      "برنامه حسابرسی به ریسک پرونده متصل نیست.",
                      "ارتباط برنامه با ریسک مرتبط را بررسی و در صورت وجود مبنای مستند ثبت کنید.")
            for test in attached:
                effective_risk = risk_id or test.get("program_risk_id")
                if effective_risk:
                    risk_ids_with_tests.add(effective_risk)

        for risk in risks:
            rid = risk.get("id")
            score = self._int(risk.get("score"))
            if rid not in risk_ids_with_programs:
                priority = "بالا" if score >= threshold else "متوسط"
                issue(priority, "ریسک", rid, risk.get("title"),
                      "برای این ریسک برنامه حسابرسی مرتبط ثبت نشده است.",
                      "پاسخ حسابرسی و برنامه رسیدگی متناسب با سطح ریسک را مستند کنید.")
            elif rid not in risk_ids_with_tests:
                issue("بالا" if score >= threshold else "متوسط", "ریسک", rid, risk.get("title"),
                      "برنامه به ریسک متصل است، اما آزمون مرتبط قابل ردیابی نیست.",
                      "اطمینان حاصل کنید برنامه دارای آزمون‌های کافی برای پاسخ به ریسک است.")

        for test in tests:
            tid = test.get("id")
            title = test.get("title")
            program = programs_by_id.get(test.get("program_id"))
            if program is None:
                issue("بالا", "آزمون", tid, title,
                      "برنامه مادر آزمون در پرونده پیدا نشد.",
                      "ارتباط آزمون با برنامه معتبر همان پرونده را بررسی کنید.")
            if not test.get("workpaper_id"):
                issue("متوسط", "آزمون", tid, title,
                      "آزمون به کاربرگ مستندکننده متصل نیست.",
                      "کاربرگ اجرای آزمون را ایجاد یا به آزمون متصل کنید.")
            elif "linked_workpaper_id" in test and test.get("linked_workpaper_id") is None:
                issue("بالا", "آزمون", tid, title,
                      "شناسه کاربرگ آزمون وجود دارد، اما کاربرگ مقصد در همین پرونده پیدا نشد.",
                      "پیوند کاربرگ را از نظر شناسه و تعلق به پرونده جاری بررسی کنید.")
            elif test.get("workpaper_risk_id") and test.get("program_risk_id") and test["workpaper_risk_id"] != test["program_risk_id"]:
                issue("بالا", "آزمون", tid, title,
                      "ریسک کاربرگ با ریسک برنامه آزمون یکسان نیست.",
                      "ارتباط ریسک‌ها را بررسی کنید؛ تفاوت فقط با توجیه و مستندسازی روشن قابل قبول است.")

            assertions = self._assertions(test.get("template_assertions"))
            if not assertions:
                issue("متوسط", "آزمون", tid, title,
                      "ادعاهای صورت‌های مالی برای آزمون ثبت نشده‌اند.",
                      "ادعاهای مرتبط را متناسب با هدف آزمون تعیین و مستند کنید.")

            test_samples = samples_by_test.get(tid, [])
            has_sample_evidence = any(
                self._has_path(s.get("evidence_path"))
                or bool(documents_by_relation.get(("sample", s.get("id"))))
                for s in test_samples
            )
            expects_evidence = self._has_path(test.get("expected_evidence"))
            if expects_evidence and test_samples and not has_sample_evidence:
                issue("بالا", "شواهد آزمون", tid, title,
                      "برای نمونه‌های آزمون، مسیر شواهد ثبت نشده است.",
                      "شواهد قابل اتکا را نگهداری و مسیر یا ارجاع آن را برای نمونه‌ها ثبت کنید.")
            if test_samples and not has_sample_evidence and not expects_evidence:
                issue("بالا" if expects_evidence else "متوسط", "شواهد آزمون", tid, title,
                      "نمونه‌های آزمون ثبت شده‌اند، اما هیچ‌کدام ارجاع شواهد قابل ردیابی ندارند.",
                      "برای هر نمونه مرتبط، مسیر یا شناسه سند پشتیبان را ثبت کنید.")
            if test_samples and any(str(s.get("result") or "") in self.EXCEPTION_RESULTS for s in test_samples):
                sample_has_finding = any(s.get("finding_id") for s in test_samples)
                if not test.get("finding_id") and not sample_has_finding:
                    issue("بالا", "آزمون", tid, title,
                          "در نمونه‌ها مورد استثنا ثبت شده، اما آزمون یا نمونه به یافته‌ای متصل نیست.",
                          "مورد را از نظر معیارهای ثبت یافته ارزیابی کنید؛ در صورت لزوم یافته را به آزمون یا نمونه مرتبط کنید.")
            if str(test.get("status") or "") in {"تأیید نهایی مدیر", "نهایی و تأیید"} and not str(test.get("conclusion") or "").strip():
                issue("بالا", "آزمون", tid, title,
                      "آزمون در وضعیت تأیید نهایی است، اما نتیجه‌گیری آن خالی است.",
                      "پیش از نهایی‌سازی، نتیجه‌گیری مستند و سازگار با شواهد ثبت شود.")

        for finding in findings:
            fid = finding.get("id")
            title = finding.get("title")
            if finding.get("risk_id") and "linked_risk_id" in finding and finding.get("linked_risk_id") is None:
                issue("بالا", "یافته", fid, title,
                      "یافته به شناسه ریسکی متصل است که در همین پرونده پیدا نشد.",
                      "پیوند ریسک یافته را بررسی و آن را به ریسک معتبر همین پرونده متصل کنید.")
            if finding.get("workpaper_id") and "linked_workpaper_id" in finding and finding.get("linked_workpaper_id") is None:
                issue("بالا", "یافته", fid, title,
                      "کاربرگ معرفی‌شده برای یافته در همین پرونده پیدا نشد.",
                      "شناسه و تعلق کاربرگ پشتیبان یافته را بررسی کنید.")
            if not finding.get("risk_id") and not finding.get("workpaper_risk_id"):
                issue("متوسط", "یافته", fid, title,
                      "یافته به ریسک مشخصی متصل نیست.",
                      "ریسک مرتبط را از طریق کاربرگ یا ارتباط مستقیم یافته تعیین کنید.")
            if not finding.get("workpaper_id"):
                issue("متوسط", "یافته", fid, title,
                      "یافته به کاربرگ پشتیبان متصل نیست.",
                      "کاربرگ حاوی شواهد و مبنای یافته را متصل کنید.")
            linked_evidence = evidence_by_finding.get(fid, [])
            linked_documents = documents_by_relation.get(("finding", fid), [])
            has_linked_document = bool(linked_documents)
            if not linked_evidence and not has_linked_document:
                issue("بالا", "شواهد یافته", fid, title,
                      "برای یافته هیچ مستند پشتیبانی در مخزن شواهد ثبت نشده است.",
                      "شواهد مؤید وضعیت، معیار، علت و آثار یافته را ثبت و ارجاع دهید.")
            elif (linked_evidence and not any(self._has_path(row.get("file_path")) for row in linked_evidence)
                  and not has_linked_document):
                issue("بالا", "شواهد یافته", fid, title,
                      "رکورد شواهد یافته وجود دارد، اما مسیر یا ارجاع فایل آن خالی است.",
                      "مسیر معتبر فایل یا شناسه محل نگهداری سند را ثبت کنید.")

        for sample in samples:
            if "linked_test_id" in sample and sample.get("linked_test_id") is None:
                issue("بالا", "نمونه آزمون", sample.get("id"), f"نمونه {sample.get('sample_no')}",
                      "نمونه به آزمونی اشاره می‌کند که در همین پرونده پیدا نشد.",
                      "پیوند نمونه به آزمون معتبر را بررسی کنید.")
            if sample.get("finding_id") and "linked_finding_id" in sample and sample.get("linked_finding_id") is None:
                issue("بالا", "نمونه آزمون", sample.get("id"), f"نمونه {sample.get('sample_no')}",
                      "نمونه به شناسه یافته‌ای اشاره می‌کند که در همین پرونده پیدا نشد.",
                      "شناسه یافته مرتبط و تعلق آن به پرونده جاری را بررسی کنید.")

        for evidence in finding_evidence:
            if "linked_finding_id" in evidence and evidence.get("linked_finding_id") is None:
                issue("بالا", "شواهد یافته", evidence.get("id"), "شواهد بدون یافته معتبر",
                      "رکورد شواهد به یافته‌ای متصل نیست که در همین پرونده وجود داشته باشد.",
                      "پیوند شواهد را بررسی کنید؛ در صورت حذف یافته، درباره نگهداری یا اصلاح رکورد تصمیم مستند بگیرید.")

        issues.sort(key=lambda item: (
            self.PRIORITY_ORDER.get(item["priority"], 9),
            item["entity_type"], item["entity_id"] or 0,
        ))
        risk_matrix = []
        for risk in risks:
            rid = risk.get("id")
            related_programs = [p for p in programs if p.get("risk_id") == rid]
            related_tests = [t for t in tests if t.get("program_risk_id") == rid]
            assertion_values = []
            for test in related_tests:
                assertion_values.extend(self._assertions(test.get("template_assertions")))
            risk_matrix.append({
                "risk_id": rid,
                "risk_title": risk.get("title"),
                "risk_score": risk.get("score"),
                "program_count": len(related_programs),
                "test_count": len(related_tests),
                "assertions": list(dict.fromkeys(assertion_values)),
                "covered": bool(related_tests),
            })

        complete_risks = len(risk_ids_with_tests)
        total_risks = len(risks)
        risks_with_program = len(risk_ids_with_programs)
        tests_with_evidence = sum(
            any(
                self._has_path(sample.get("evidence_path"))
                or bool(documents_by_relation.get(("sample", sample.get("id"))))
                for sample in samples_by_test.get(test.get("id"), [])
            )
            for test in tests
        )
        samples_with_document = sum(
            bool(documents_by_relation.get(("sample", sample.get("id"))))
            for sample in samples
        )
        findings_with_evidence = sum(
            any(self._has_path(row.get("file_path")) for row in evidence_by_finding.get(finding.get("id"), []))
            or bool(documents_by_relation.get(("finding", finding.get("id"))))
            for finding in findings
        )
        end_to_end_findings = sum(
            bool((finding.get("risk_id") or finding.get("workpaper_risk_id"))
                 and finding.get("workpaper_id") and finding.get("linked_workpaper_id")
                 and (any(self._has_path(row.get("file_path")) for row in evidence_by_finding.get(finding.get("id"), []))
                      or bool(documents_by_relation.get(("finding", finding.get("id"))))))
            for finding in findings
        )
        pct = lambda numerator, denominator: round(numerator / denominator * 100, 1) if denominator else 100.0
        return {
            "project_id": data.get("project_id"),
            "summary": {
                "risk_count": total_risks,
                "program_count": len(programs),
                "test_count": len(tests),
                "finding_count": len(findings),
                "issue_count": len(issues),
                "high_priority_count": sum(i["priority"] in {"فوری", "بالا"} for i in issues),
                "risks_with_test_count": complete_risks,
                "risk_test_coverage_percent": pct(complete_risks, total_risks),
                "risk_program_coverage_percent": pct(risks_with_program, total_risks),
                "tests_with_evidence_count": tests_with_evidence,
                "document_link_count": len(document_links),
                "risk_document_count": sum(bool(documents_by_relation.get(("risk", row.get("id")))) for row in risks),
                "program_document_count": sum(bool(documents_by_relation.get(("audit_program", row.get("id")))) for row in programs),
                "test_document_count": sum(bool(documents_by_relation.get(("audit_test", row.get("id")))) for row in tests),
                "workpaper_document_count": sum(bool(documents_by_relation.get(("workpaper", row.get("id")))) for row in workpapers),
                "samples_with_document_count": samples_with_document,
                "sample_document_coverage_percent": pct(samples_with_document, len(samples)),
                "risk_document_coverage_percent": pct(sum(bool(documents_by_relation.get(("risk", row.get("id")))) for row in risks), len(risks)),
                "program_document_coverage_percent": pct(sum(bool(documents_by_relation.get(("audit_program", row.get("id")))) for row in programs), len(programs)),
                "test_document_coverage_percent": pct(sum(bool(documents_by_relation.get(("audit_test", row.get("id")))) for row in tests), len(tests)),
                "workpaper_document_coverage_percent": pct(sum(bool(documents_by_relation.get(("workpaper", row.get("id")))) for row in workpapers), len(workpapers)),
                "test_evidence_coverage_percent": pct(tests_with_evidence, len(tests)),
                "findings_with_evidence_count": findings_with_evidence,
                "finding_evidence_coverage_percent": pct(findings_with_evidence, len(findings)),
                "end_to_end_findings_count": end_to_end_findings,
                "end_to_end_finding_coverage_percent": pct(end_to_end_findings, len(findings)),
                "distinct_assertion_count": len({a for row in risk_matrix for a in row["assertions"]}),
                "tests_without_assertions": sum(not self._assertions(t.get("template_assertions")) for t in tests),
            },
            "risk_matrix": risk_matrix,
            "issues": issues,
            "limitations": [
                "این گزارش فقط پیوندهای ثبت‌شده و خلأهای قابل تشخیص از داده‌های موجود را نشان می‌دهد.",
                "وجود پیوند یا مسیر فایل به‌تنهایی کفایت، اصالت یا قابلیت اتکای شواهد را اثبات نمی‌کند.",
                "پیشنهادها هیچ ریسک، یافته، نتیجه آزمون یا تصمیم تأییدی را خودکار تغییر نمی‌دهند.",
            ],
        }

    def for_project(self, project_id, repository=None, *, high_risk_threshold=16):
        from repositories.audit_traceability_repository import AuditTraceabilityRepository
        repo = repository or AuditTraceabilityRepository()
        return self.build_report(repo.for_project(project_id), high_risk_threshold=high_risk_threshold)
