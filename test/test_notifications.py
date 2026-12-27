from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock, Mock

from utils.formattingUtils import messageSplitter


class NotificationTest(IsolatedAsyncioTestCase):
    async def split(self, text, lines=10):
        channel = AsyncMock()
        course = Mock(URL="https://example.org/")
        course.name = "Course"
        await messageSplitter(Mock(), channel, text, lines, "Discussion", course, "NEW", 0)
        embeds = [call.kwargs["embed"] for call in channel.send.await_args_list]
        for i, embed in enumerate(embeds, 1):
            self.assertIn(f"{i}/{len(embeds)}", embed.title)
            self.assertTrue(embed.description.strip())
            self.assertLessEqual(len(embed.description), 4096)
        return [embed.description for embed in embeds]

    async def test_long_single_line_is_not_dropped(self):
        text = "λ" * 9000
        self.assertEqual(await self.split(text), [text[:4096], text[4096:8192], text[8192:]])

    async def test_break_between_lines_before_reaching_discord_limit(self):
        first, last = "x" * 3000 + "\n", "z" * 2000
        self.assertEqual(await self.split(first + last), [first, last])

    async def test_line_limit_and_final_line_without_newline(self):
        self.assertEqual(await self.split("one\ntwo\nthree", 2), ["one\ntwo\n", "three"])
        self.assertEqual(await self.split("one\ntwo\nthree\n", 2), ["one\ntwo\n", "three\n"])

    async def test_exact_limit_followed_by_newline(self):
        text = "x" * 4096
        self.assertEqual(await self.split(text + "\n"), [text])
