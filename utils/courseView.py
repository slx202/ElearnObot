import math
import sqlite3
from contextlib import closing

import nextcord
from nextcord.ui import Button, Select, View, button

from utils.formattingUtils import filesizeConversion, textClipper


class CourseView(View):
    """Keep the course picker and the selected course's results on separate pages."""

    COURSES_PER_PAGE = 25  # Discord's limit for a string select

    def __init__(self, config, appLogger, itemsPerPage, color):
        super().__init__()
        self.dbPath = config.SQLITE_DB_PATH
        self.appLogger = appLogger
        self.itemsPerPage = itemsPerPage
        self.color = color
        with closing(sqlite3.connect(self.dbPath)) as db:
            self.courses = db.execute("SELECT Fullname, courseID FROM Courses ORDER BY courseID").fetchall()
        if not self.courses:
            return

        self.courseSelect = Select(placeholder="Choose a course", row=1)
        self.courseSelect.callback = self.selectCourse
        self.add_item(self.courseSelect)
        if len(self.courses) <= self.COURSES_PER_PAGE:
            self.remove_item(self.previousCourses)
            self.remove_item(self.nextCourses)
        self.showCourses(0)

    def showCourses(self, start):
        self.start = start
        end = min(start + self.COURSES_PER_PAGE, len(self.courses))
        self.courseSelect.options = [
            nextcord.SelectOption(label=textClipper(name, 100), value=str(courseID))
            for name, courseID in self.courses[start:end]
        ]
        if len(self.courses) > self.COURSES_PER_PAGE:
            self.courseSelect.placeholder = f"Choose a course ({start + 1}-{end} of {len(self.courses)})"
        self.previousCourses.disabled = start == 0
        self.nextCourses.disabled = end == len(self.courses)

        self.items = []
        self.currentPage = 1
        self.totalPages = 0
        self.leftCallback.disabled = self.rightCallback.disabled = True

    @button(label="Previous courses", row=2)
    async def previousCourses(self, button: Button, interaction: nextcord.Interaction):
        if not button.disabled:
            self.showCourses(self.start - self.COURSES_PER_PAGE)
            await interaction.response.edit_message(content="Select a course:", embed=None, view=self)

    @button(label="Next courses", row=2)
    async def nextCourses(self, button: Button, interaction: nextcord.Interaction):
        if not button.disabled:
            self.showCourses(self.start + self.COURSES_PER_PAGE)
            await interaction.response.edit_message(content="Select a course:", embed=None, view=self)

    async def selectCourse(self, interaction: nextcord.Interaction):
        courseID = int(self.courseSelect.values[0])
        self.appLogger.dc_print(f"User {interaction.user} selected course with ID {courseID} in the {self.name} menu")
        with closing(sqlite3.connect(self.dbPath)) as db:
            self.items = db.execute(self.query, (courseID,)).fetchall()
        self.totalPages = math.ceil(len(self.items) / self.itemsPerPage)
        self.appLogger.dc_print(f"Responding with {self.totalPages} pages!")
        await self.showPage(interaction, 1)

    async def showPage(self, interaction, page):
        self.currentPage = page
        self.leftCallback.disabled = page <= 1
        self.rightCallback.disabled = page >= self.totalPages
        if not self.items:
            await interaction.response.edit_message(content=f"No {self.name.lower()} found for this course.", embed=None, view=self)
            return

        embed = nextcord.Embed(color=self.color, title=f"**Page {page}/{self.totalPages}**")
        start = (page - 1) * self.itemsPerPage
        for row in self.items[start:start + self.itemsPerPage]:
            embed.add_field(name=row[0], value=self.fieldValue(row))
        await interaction.response.edit_message(content="", embed=embed, view=self)

    @button(emoji="◀️", style=nextcord.ButtonStyle.blurple, row=0)
    async def leftCallback(self, button: Button, interaction: nextcord.Interaction):
        if not button.disabled:
            self.appLogger.dc_print(f"User {interaction.user} requested prev page in {self.name}")
            await self.showPage(interaction, self.currentPage - 1)

    @button(emoji="▶️", style=nextcord.ButtonStyle.blurple, row=0)
    async def rightCallback(self, button: Button, interaction: nextcord.Interaction):
        if not button.disabled:
            self.appLogger.dc_print(f"User {interaction.user} requested next page in {self.name}")
            await self.showPage(interaction, self.currentPage + 1)


class FilesView(CourseView):
    name = "Files"
    query = "SELECT Filename, URL, Size FROM Files WHERE courseID=?"

    def __init__(self, config, appLogger):
        super().__init__(config, appLogger, config.FILES_PER_PAGE, config.FILE_EMBED_COLOR)

    def fieldValue(self, row):
        return f"{filesizeConversion(row[2])} | [Download]({row[1].replace('webservice/', '')})"


class DiscussionsView(CourseView):
    name = "Discussions"
    query = "SELECT Name, URL FROM Discussions WHERE courseID=?"

    def __init__(self, config, appLogger):
        super().__init__(config, appLogger, config.DISCUSSIONS_PER_PAGE, config.DISCUSSION_EMBED_COLOR)

    def fieldValue(self, row):
        return f"[Link]({row[1]})"
