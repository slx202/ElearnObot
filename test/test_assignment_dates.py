import runpy
import sqlite3
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock, Mock, patch

from nextcord.ext import commands, tasks

from utils import moodleUtils


def detail(moduleID, due):
    return {"id": moduleID + 100, "cmid": moduleID, "allowsubmissionsfromdate": due - 10, "duedate": due}


class AssignmentDatesTest(IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "test.db"
        config = Mock(SQLITE_DB_PATH=self.path, RANDOMIZE_UPDATE_INTERVAL=False,
                      UPDATE_MINUTES=90, DOWNLOAD_FILES=False, FILE_EMBED_COLOR=0)
        logger = patch("utils.loggingUtils.prepare_logger")
        logger.start()
        self.addCleanup(logger.stop)
        # bot.py normally starts polling and connects to Discord on import.
        with patch("sys.argv", ["bot.py"]), patch("utils.config.Config", return_value=config), \
             patch("socket.gethostbyname"), patch.object(tasks.Loop, "start"), \
             patch.object(commands.Bot, "run"):
            bot = runpy.run_path("bot.py")
        self.check = bot["check"]
        self.channel = Mock(send=AsyncMock())
        bot["client"].get_channel = Mock(return_value=self.channel)
        self.api = Mock()
        self.api.getCourses.return_value = [
            {"id": i, "fullname": f"Course {i}", "summary": ""} for i in (1, 2)
        ]
        self.api.getCourseData.side_effect = lambda courseID: [{"modules": [
            {"id": i, "modname": "assign", "name": str(i), "url": "https://example.org/",
             "dates": [{"timestamp": 10}, {"timestamp": 20}]}
            for i in ((11, 12) if courseID == 1 else (21,))
        ]}]

    async def refresh(self, response):
        self.api.getAssignments.reset_mock()
        self.api.getAssignments.return_value = response
        with patch.object(moodleUtils, "moodleInterface", return_value=self.api):
            await self.check()
        self.api.getAssignments.assert_called_once_with(courseIDs=[1, 2])
        with closing(sqlite3.connect(self.path)) as db:
            return db.execute("SELECT ID, TimeOpened, TimeDue FROM Assignments ORDER BY ID").fetchall()

    async def test_match_by_course_module_even_when_reordered(self):
        dates = await self.refresh({"courses": [
            {"id": 2, "assignments": [detail(21, 300)]},
            {"id": 1, "assignments": [detail(12, 200), detail(11, 100)]},
        ]})
        self.assertEqual(dates, [(11, 90, 100), (12, 190, 200), (21, 290, 300)])

    async def test_use_course_dates_when_new_module_has_no_details(self):
        dates = await self.refresh({"exception": "error", "message": "Unavailable"})
        self.assertEqual(dates, [(11, 10, 20), (12, 10, 20), (21, 10, 20)])

    async def test_missing_details_do_not_overwrite_known_dates(self):
        dates = await self.refresh({"courses": [
            {"id": 1, "assignments": [detail(11, 100), detail(12, 200)]},
            {"id": 2, "assignments": [detail(21, 300)]},
        ]})
        self.assertEqual(await self.refresh({"exception": "error", "message": "Unavailable"}), dates)
        self.assertEqual(await self.refresh({"courses": [
            {"id": 1, "assignments": [detail(12, 200)]},
        ]}), dates)
        self.channel.send.assert_not_awaited()
        updated = await self.refresh({"courses": [
            {"id": 2, "assignments": [detail(21, 400)]},
        ]})
        self.assertEqual(updated, [(11, 90, 100), (12, 190, 200), (21, 390, 400)])
        self.channel.send.assert_awaited_once()
