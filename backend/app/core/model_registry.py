from app.users.models import UserTable
from app.courses.models import CourseTable
from app.lessons.models import LessonTable
from app.vocabulary.models import WordTable
from app.associations.models import AssociationTable
from app.exercises.models import ExerciseTable, AttemptTable
from app.training.models import TrainingSessionTable

TABLES = (UserTable, CourseTable, LessonTable, WordTable, AssociationTable,
          ExerciseTable, TrainingSessionTable, AttemptTable)
