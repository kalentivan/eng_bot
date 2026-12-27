from app.core import model_registry  # noqa: F401
from app.associations.repository import AssociationRepository
from app.associations.service import AssociationService
from app.courses.repository import CourseRepository
from app.courses.service import CourseService
from app.exercises.repository import AttemptRepository, ExerciseRepository
from app.exercises.service import ExerciseService
from app.lessons.repository import LessonRepository
from app.lessons.service import LessonService
from app.progress.service import ProgressService
from app.training.repository import TrainingSessionRepository
from app.training.service import TrainingService
from app.users.repository import UserRepository
from app.users.service import UserService
from app.vocabulary.repository import WordRepository
from app.vocabulary.service import VocabularyService


class Services:
    def __init__(self, container):
        repo = container.get_repository
        self.users = UserService(repo(UserRepository))
        self.courses = CourseService(repo(CourseRepository))
        self.lessons = LessonService(repo(LessonRepository))
        self.vocabulary = VocabularyService(repo(WordRepository))
        self.associations = AssociationService(repo(AssociationRepository), self.vocabulary)
        self.training = TrainingService(repo(TrainingSessionRepository))
        self.exercises = ExerciseService(repo(ExerciseRepository), repo(AttemptRepository),
                                         self.lessons, self.training)
        self.progress = ProgressService(self.lessons, self.exercises, repo(AttemptRepository))
