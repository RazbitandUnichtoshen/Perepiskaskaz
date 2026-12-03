import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import storage
def setup_db(tmp_path,monkeypatch):
 monkeypatch.setattr(storage,"DB",tmp_path/"skaz-projects.db");storage.init_db()
def test_projects_progress_is_persistent_and_idempotent(tmp_path,monkeypatch):
 setup_db(tmp_path,monkeypatch);import skaz_projects
 monkeypatch.setattr(skaz_projects,"_pick",lambda *a:0)
 a=skaz_projects.advance_skaz_projects(4,{"kind":"discovery"},{"location":"Кагалот"},"day-4")
 assert len(a)==1 and a[0]["project_slug"]=="amulet_study" and a[0]["progress"]==1
 assert skaz_projects.advance_skaz_projects(4,{"kind":"discovery"},{"location":"другое место"},"replay")==[]
 p=next(x for x in skaz_projects.get_skaz_projects() if x["slug"]=="amulet_study")
 assert p["progress"]==1 and p["last_progress_day"]==4
 assert len(skaz_projects.get_skaz_project_log("amulet_study"))==1
def test_project_completes_only_after_all_milestones(tmp_path,monkeypatch):
 setup_db(tmp_path,monkeypatch);import skaz_projects
 monkeypatch.setattr(skaz_projects,"_pick",lambda *a:0);events=[]
 for day in range(5):events.extend(skaz_projects.advance_skaz_projects(day,{"kind":"work"},{"location":"Нижний край"},f"day-{day}"))
 p=next(x for x in skaz_projects.get_skaz_projects() if x["slug"]=="amulet_study")
 assert p["status"]=="completed" and p["progress"]==p["target"]==5
 assert p["completed_day"]==4 and events[-1]["event_type"]=="completed"
 assert len(skaz_projects.get_skaz_project_log("amulet_study"))==5
def test_quiet_day_does_not_force_progress(tmp_path,monkeypatch):
 setup_db(tmp_path,monkeypatch);import skaz_projects
 monkeypatch.setattr(skaz_projects,"_pick",lambda *a:99)
 assert skaz_projects.advance_skaz_projects(2,{"kind":"quiet"},{"location":"Кагалот"},"quiet")==[]
 assert all(p["progress"]==0 for p in skaz_projects.get_skaz_projects("active"))
def test_projects_are_visible_in_context_and_report(tmp_path,monkeypatch):
 setup_db(tmp_path,monkeypatch);import skaz_projects
 monkeypatch.setattr(skaz_projects,"_pick",lambda *a:0)
 skaz_projects.advance_skaz_projects(0,{"kind":"discovery"},{"location":"Кагалот"},"day-0")
 assert "ДОЛГОСРОЧНЫЕ ЛИЧНЫЕ ДЕЛА" in skaz_projects.format_projects_context()
 assert "этап 1 из 5" in skaz_projects.format_projects_context()
 assert "Что у меня сейчас на уме" in skaz_projects.format_projects_report()

def test_projects_do_not_progress_before_their_start_day(tmp_path,monkeypatch):
 setup_db(tmp_path,monkeypatch);import skaz_projects
 monkeypatch.setattr(skaz_projects,"_pick",lambda *a:0)
 skaz_projects.ensure_skaz_projects(12,"upgrade-day")
 assert skaz_projects.advance_skaz_projects(11,{"kind":"work"},{"location":"Кагалот"},"old-day")==[]
 project=next(p for p in skaz_projects.get_skaz_projects() if p["slug"]=="amulet_study")
 assert project["progress"]==0 and project["start_day"]==12
