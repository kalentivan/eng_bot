from backend.app.associations.models import AssociationTable
from backend.app.courses.models import CourseTable
from backend.app.exercises.models import AttemptTable, ExerciseTable
from backend.app.lessons.models import LessonTable
from backend.app.training.models import TrainingSessionTable
from backend.app.users.models import UserTable
from backend.app.vocabulary.models import WordTable

TABLES = (
    UserTable,
    CourseTable,
    LessonTable,
    WordTable,
    AssociationTable,
    ExerciseTable,
    TrainingSessionTable,
    AttemptTable,
)
