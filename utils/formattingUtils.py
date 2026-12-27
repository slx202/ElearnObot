import nextcord
import utils.loggingUtils as logutils
import utils.moodleUtils as mdlutils

def filesizeConversion(bytes):
    out = int(bytes)/1024.0
    if out > 1024:
        out = out/1024.0
        return "{}MiB".format(round(out, 2))
    return "{}kiB".format(round(out, 2))

def _messageParts(message: str, maxLines: int):
    # Keep lines together unless a single line exceeds Discord's description limit.
    maxLength = 4096
    part = ""
    lines = 0
    for line in message.splitlines(keepends=True):
        for start in range(0, len(line), maxLength):
            piece = line[start:start + maxLength]
            if lines >= maxLines or len(part) + len(piece) > maxLength:
                if part.strip():
                    yield part
                part = ""
                lines = 0
            part += piece
            lines += 1
    if part.strip():
        yield part

async def messageSplitter(appLogger: logutils.ApplicationLogger, channel, message: str,
                          itemsCountPerMessage: int, itemType: str, course: mdlutils.Course, itemState: str, embedColor: int):
    parts = list(_messageParts(message, itemsCountPerMessage))
    for index, part in enumerate(parts, 1):
        embed = nextcord.Embed(title=f"{itemType} list: {index}/{len(parts)}", color=embedColor, description=part)
        embed.set_author(name=f"{itemState} {itemType} in course: {course.name}", url=course.URL)
        appLogger.dc_print(f"Sending {itemState} {itemType} in course {course.name} by parts (too many characters for single message!). Progress: {index}/{len(parts)}")
        await channel.send(embed=embed)

def textClipper(text: str, char_limit: int) -> str:
    if len(text) > char_limit:
        return text[:char_limit-3] + "..."
    elif len(text) == 0:
        return "Empty"
    else:
        return text
