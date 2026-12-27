from app.associations.models import AssociationTable
from app.courses.models import CourseTable
from app.exercises.models import AttemptTable, ExerciseTable
from app.lessons.models import LessonTable
from app.training.models import TrainingSessionTable
from app.users.models import UserTable
from app.vocabulary.models import WordTable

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
