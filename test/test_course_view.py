import sqlite3
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock, Mock

from utils.courseView import DiscussionsView, FilesView


class CourseViewTest(IsolatedAsyncioTestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.config = SimpleNamespace(
            SQLITE_DB_PATH=Path(tmp.name) / "test.db",
            FILES_PER_PAGE=1, FILE_EMBED_COLOR=0,
            DISCUSSIONS_PER_PAGE=1, DISCUSSION_EMBED_COLOR=0,
        )
        self.db = sqlite3.connect(self.config.SQLITE_DB_PATH)
        self.addCleanup(self.db.close)
        self.db.executescript(Path("Database/tables.sql").read_text())
        self.interaction = SimpleNamespace(user="student", response=AsyncMock())

    def setCourses(self, count):
        self.db.execute("DELETE FROM Courses")
        self.db.executemany("INSERT INTO Courses VALUES (?, ?, '')",
                            [(i, f"Course {i}") for i in range(1, count + 1)])
        self.db.commit()

    async def test_every_course_is_reachable(self):
        for count in (0, 1, 25, 26, 27, 50, 51):
            self.setCourses(count)
            for viewClass in (FilesView, DiscussionsView):
                with self.subTest(count=count, view=viewClass):
                    view = viewClass(self.config, Mock())
                    self.assertEqual(len(view.courses), count)
                    if not count:
                        continue
                    self.assertEqual(view.nextCourses in view.children, count > 25)
                    self.assertTrue(view.previousCourses.disabled)
                    ids = []
                    for start in range(0, count, 25):
                        options = view.courseSelect.options
                        self.assertEqual(len(options), min(count - start, 25))
                        ids.extend(int(o.value) for o in options)
                        if start + 25 < count:
                            await view.nextCourses.callback(self.interaction)
                    self.assertTrue(view.nextCourses.disabled)
                    self.assertEqual(ids, list(range(1, count + 1)))

    async def test_changing_course_resets_content_pagination(self):
        self.setCourses(27)
        for i, course in enumerate((1, 1, 27, 2)):
            self.db.execute("INSERT INTO Files(courseID, Filename, Size, TimeModified, URL) VALUES (?, ?, 1, 0, 'url')",
                            (course, f"Item {i}"))
            self.db.execute("INSERT INTO Discussions VALUES (?, ?, ?, 'url', 0, '', NULL)",
                            (i, course, f"Item {i}"))
        self.db.commit()

        for viewClass in (FilesView, DiscussionsView):
            view = viewClass(self.config, Mock())
            edit = self.interaction.response.edit_message
            view.courseSelect.refresh_state({"values": ["1"]}, None, None)
            await view.courseSelect.callback(self.interaction)
            await view.rightCallback.callback(self.interaction)
            self.assertEqual(edit.call_args.kwargs["embed"].fields[0].name, "Item 1")
            view.courseSelect.refresh_state({"values": ["2"]}, None, None)
            await view.courseSelect.callback(self.interaction)
            self.assertIn("1/1", edit.call_args.kwargs["embed"].title)
            await view.nextCourses.callback(self.interaction)
            self.assertIsNone(edit.call_args.kwargs["embed"])
            self.assertTrue(view.leftCallback.disabled and view.rightCallback.disabled)
            view.courseSelect.refresh_state({"values": ["27"]}, None, None)
            await view.courseSelect.callback(self.interaction)
            embed = edit.call_args.kwargs["embed"]
            self.assertEqual(embed.fields[0].name, "Item 2")
            self.assertIn("1/1", embed.title)
            view.courseSelect.refresh_state({"values": ["26"]}, None, None)
            await view.courseSelect.callback(self.interaction)
            self.assertIsNone(edit.call_args.kwargs["embed"])
            self.assertIn("No ", edit.call_args.kwargs["content"])
            await view.previousCourses.callback(self.interaction)
            self.assertEqual(view.courseSelect.options[0].value, "1")
