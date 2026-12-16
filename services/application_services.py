
from repositories.project_repository import ProjectRepository
from repositories.risk_repository import RiskRepository
from repositories.workpaper_repository import WorkpaperRepository
from repositories.finding_repository import FindingRepository
from repositories.trial_balance_repository import TrialBalanceRepository
from repositories.team_repository import TeamRepository
from repositories.audit_test_repository import AuditTestRepository

from services import (
    benford_service,
    beneish_service,
    sampling_service,
    trial_balance_service
)

from services.audit_test_service import AuditTestService
from services.audit_template_service import AuditTemplateService
from services.team_communication_service import TeamCommunicationService
from services.live_planning_service import LivePlanningService
from services.planning_integration_service import PlanningIntegrationService
from services.finding_lifecycle_service import FindingLifecycleService
from services.revenue_sales_library_service import RevenueSalesLibraryService


class ApplicationServices:

    def __init__(self):
        self.projects = ProjectRepository()
        self.risks = RiskRepository()
        self.workpapers = WorkpaperRepository()
        self.findings = FindingRepository()
        self.finding_lifecycle = FindingLifecycleService()
        self.trial_balance = TrialBalanceRepository()
        self.team = TeamRepository()
        self.team_communications = TeamCommunicationService()

        self.audit_tests = AuditTestService(
            AuditTestRepository()
        )
        self.audit_templates = AuditTemplateService()
        self.live_planning = LivePlanningService()
        self.planning_integration = PlanningIntegrationService()
        self.revenue_sales_library = RevenueSalesLibraryService()

        self.benford = benford_service
        self.beneish = beneish_service
        self.sampling = sampling_service
        self.trial_balance_tools = trial_balance_service
