"""Shared, framework-independent policy checks for approval workflows.

The application currently has more than one persisted approval state machine.
This module centralizes the invariants they must all enforce without merging
or migrating their distinct histories and status vocabularies.
"""


class ApprovalPolicy:
    """Pure validation helpers shared by approval repositories and services."""

    @staticmethod
    def require_active_member(member, message=None):
        if not member or not member.get("is_active", 0):
            raise ValueError(
                message or "عضو انتخاب‌شده فعال نیست یا به این پرونده تعلق ندارد."
            )
        return member

    @staticmethod
    def require_role(member, allowed_roles, message=None):
        ApprovalPolicy.require_active_member(member)
        if member.get("role") not in set(allowed_roles):
            raise ValueError(
                message or "نقش عضو انتخاب‌شده اجازه انجام این عملیات را ندارد."
            )
        return member

    @staticmethod
    def require_distinct_members(*member_ids, message=None):
        if any(member_id is None for member_id in member_ids):
            raise ValueError(message or "شناسه تمام اعضای گردش تأیید الزامی است.")
        if len(set(member_ids)) != len(member_ids):
            raise ValueError(message or "اعضای گردش تأیید باید اشخاص متفاوتی باشند.")
        return True

    @staticmethod
    def require_return_comment(decision, comment, message=None):
        if decision == "return" and not str(comment or "").strip():
            raise ValueError(message or "برای برگشت جهت اصلاح، درج توضیحات الزامی است.")
        return str(comment or "").strip()
