from backend.app.associations.models import AssociationTable
from backend.app.courses.models import CourseTable
from backend.app.exercises.models import AttemptTable, AttemptTicketTable, ExerciseTable
from backend.app.integrations.ai.models import GenerationTable
from backend.app.lessons.models import LessonTable
from backend.app.training.models import AudioListenTable, TrainingSessionTable
from backend.app.users.models import UserTable
from backend.app.vocabulary.models import LessonWordTable, PersonalWordTable, WordTable

TABLES = (
    UserTable,
    CourseTable,
    LessonTable,
    WordTable,
    LessonWordTable,
    PersonalWordTable,
    GenerationTable,
    AssociationTable,
    ExerciseTable,
    TrainingSessionTable,
    AudioListenTable,
    AttemptTable,
    AttemptTicketTable,
)
