from backend.app.associations.repository import AssociationRepository
from backend.app.associations.service import AssociationService
from backend.app.core import model_registry  # noqa: F401
from backend.app.courses.repository import CourseRepository
from backend.app.courses.service import CourseService
from backend.app.exercises.repository import AttemptRepository, ExerciseRepository
from backend.app.exercises.service import ExerciseService
from backend.app.lessons.repository import LessonRepository
from backend.app.lessons.service import LessonService
from backend.app.progress.service import ProgressService
from backend.app.training.repository import TrainingSessionRepository
from backend.app.training.service import TrainingService
from backend.app.users.repository import UserRepository
from backend.app.users.service import UserService
from backend.app.vocabulary.repository import WordRepository
from backend.app.vocabulary.service import VocabularyService


class Services:
    def __init__(self, container):
        repo = container.get_repository
        self.users = UserService(repo(UserRepository))
        self.courses = CourseService(repo(CourseRepository))
        self.lessons = LessonService(repo(LessonRepository))
        self.vocabulary = VocabularyService(repo(WordRepository))
        self.associations = AssociationService(repo(AssociationRepository), self.vocabulary)
        self.training = TrainingService(repo(TrainingSessionRepository))
        self.exercises = ExerciseService(
            repo(ExerciseRepository), repo(AttemptRepository), self.lessons, self.training
        )
        self.progress = ProgressService(self.lessons, self.exercises, repo(AttemptRepository))
