from app.models import ContractModel
from app.models.learning import LearningPath
from app.database.connection import connect
from app.database.identity import require_learning_owner
from app.services.gamification import Gamification, gamification
from app.services.mistakes import mistakes
from app.services.review import due_reviews, review_history
from app.services.statistics import statistics
from app.services.study_sessions import stats as study_time_stats

class NextLesson(ContractModel):
 path_id: str
 lesson_id: str
 title: str

class ReviewMastery(ContractModel):
 attempts: int
 correct: int
 success_percent: float | None

class Dashboard(ContractModel):
 total_lessons: int
 completed_lessons: int
 completion_percent: float | None
 active_courses: list[LearningPath]
 next_lesson: NextLesson | None
 gamification: Gamification
 learning_seconds: int
 confirmed_learning_seconds: int
 legacy_learning_seconds: int
 unresolved_mistakes: int
 reviews_due_today: int
 review_mastery: ReviewMastery

def dashboard(service,credentials):
 stats=statistics(service.database_path,credentials)
 paths=service.list_paths(credentials,'active')
 next_lesson=None
 for path in paths:
  for stage in path.stages:
   for lesson in stage.lessons:
    if lesson.status in {'available','in_progress'}:
     next_lesson=NextLesson(path_id=path.id,lesson_id=lesson.id,title=lesson.title); break
   if next_lesson: break
  if next_lesson: break
 with connect(service.database_path) as db:
  owner=require_learning_owner(db,credentials)
  seconds=db.execute('''SELECT coalesce(sum(t.seconds),0) FROM learning_time_events t JOIN learning_paths p ON p.id=t.path_id WHERE p.guest_id=? AND p.lifecycle!='deleted' ''',(owner,)).fetchone()[0]
 time_stats=study_time_stats(service,credentials)
 history=review_history(service,credentials)
 correct=sum(r.is_correct for r in history)
 return Dashboard(total_lessons=stats['total_lessons'],completed_lessons=stats['completed_lessons'],completion_percent=stats['completion_percent'],active_courses=paths,next_lesson=next_lesson,gamification=gamification(service,credentials),learning_seconds=seconds+time_stats.confirmed_total_seconds,confirmed_learning_seconds=time_stats.confirmed_total_seconds,legacy_learning_seconds=seconds,unresolved_mistakes=len(mistakes(service,credentials)),reviews_due_today=len(due_reviews(service,credentials)),review_mastery=ReviewMastery(attempts=len(history),correct=correct,success_percent=round(100*correct/len(history),2) if history else None))
