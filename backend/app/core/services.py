from backend.app.associations.repository import AssociationRepository
from backend.app.associations.service import AssociationService
from backend.app.billing.repository import PaymentRepository
from backend.app.billing.service import BillingService
from backend.app.core import model_registry  # noqa: F401
from backend.app.courses.repository import CourseRepository
from backend.app.courses.service import CourseService
from backend.app.exercises.repository import (
    AttemptRepository,
    AttemptTicketRepository,
    ExerciseRepository,
)
from backend.app.exercises.service import ExerciseService
from backend.app.integrations.ai.repository import GenerationRepository
from backend.app.integrations.ai.service import MnemonicService
from backend.app.lessons.repository import LessonRepository
from backend.app.lessons.service import LessonService
from backend.app.progress.service import ProgressService
from backend.app.training.repository import AudioListenRepository, TrainingSessionRepository
from backend.app.training.service import TrainingService
from backend.app.users.repository import UserRepository
from backend.app.users.service import UserService
from backend.app.vocabulary.repository import (
    LessonWordRepository,
    PersonalWordRepository,
    WordRepository,
)
from backend.app.vocabulary.service import VocabularyService


class Services:
    def __init__(
        self,
        container,
        written_limit_seconds=5,
        mnemonic_provider=None,
        daily_limit=20,
        minute_limit=6,
        billing_enabled=False,
        billing_test_mode=False,
    ):
        repo = container.get_repository
        self.users = UserService(repo(UserRepository))
        self.billing = BillingService(repo(PaymentRepository), billing_enabled, billing_test_mode)
        self.courses = CourseService(repo(CourseRepository))
        self.lessons = LessonService(repo(LessonRepository))
        self.vocabulary = VocabularyService(
            repo(WordRepository), repo(LessonWordRepository), repo(PersonalWordRepository)
        )
        self.associations = AssociationService(repo(AssociationRepository), self.vocabulary)
        self.mnemonics = MnemonicService(
            repo(GenerationRepository),
            self.vocabulary,
            mnemonic_provider,
            daily_limit,
            minute_limit,
        )
        self.training = TrainingService(
            repo(TrainingSessionRepository), repo(AudioListenRepository)
        )
        self.exercises = ExerciseService(
            repo(ExerciseRepository),
            repo(AttemptRepository),
            repo(AttemptTicketRepository),
            self.lessons,
            self.training,
            written_limit_seconds,
        )
        self.progress = ProgressService(
            self.lessons, self.exercises, repo(AttemptRepository), self.vocabulary, self.training
        )
