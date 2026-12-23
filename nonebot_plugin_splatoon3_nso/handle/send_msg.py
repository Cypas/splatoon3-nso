from .qq_md import nso_general_md, login_md, c2c_login_md, push_md, more_nso_help_md, report_md, new_user_added_md, \
    full_message_check_md, admin_help_md
from ..utils import DIR_RESOURCE, get_msg_id, get_time_now_china, trigger_with_probability, get_image_size
from ..utils.bot import *
from ..config import plugin_config
from ..utils.cos_upload import cos_uploader, cos_upload_file
import time

from nonebot.adapters.qq.models import Media

require("nonebot_plugin_htmlrender")
from nonebot_plugin_htmlrender import md_to_pic


async def report_notify_to_channel(platform: str, user_id: str, msg: str, _type='job'):
    """stat同步 和 report 通知到频道"""
    # 通知标题
    msg_id = get_msg_id(platform, user_id)
    title = f"#{msg_id}"
    # 去掉msg原有的md格式
    msg = msg.replace("```\n", "")
    msg = msg.replace("```", "")

    msg = f"{title}\n{msg}"

    # 消息过滤处理
    if platform == "Telegram":
        if "stat.ink" in msg:
            msg = msg.replace('Exported', '#Exported')
        else:
            if "早报" in msg:
                msg = '#report\n' + msg
    elif platform == "OneBot V12":
        msg = msg.replace('```', '').strip()
    elif platform == "Kaiheila":
        pass
    await notify_to_channel(msg, _type=_type)


async def cron_notify_to_channel(title: str, mode: str, msg: str = "", _type='job'):
    """任务处理通知到频道"""
    str_mode = ""
    match mode:
        case "start":
            str_mode = "▶"
        case "end":
            str_mode = "✅"
        case "error":
            str_mode = "❎"

    title = f"#{title} {str_mode}\n"
    str_time = get_time_now_china().strftime("%m-%d %H:%M")
    title += str_time
    if msg:
        title += "\n"
    _msg = f"{title}{msg}"
    await notify_to_channel(_msg, _type)


notify_tg_bot_id = str(plugin_config.splatoon3_notify_tg_bot_id)
tg_c_chat_id = str(plugin_config.splatoon3_tg_channel_msg_chat_id)
tg_c_job_id = str(plugin_config.splatoon3_tg_channel_job_chat_id)

notify_kk_bot_id = str(plugin_config.splatoon3_notify_kk_bot_id)
kk_c_chat_id = str(plugin_config.splatoon3_kk_channel_msg_chat_id)
kk_c_job_id = str(plugin_config.splatoon3_kk_channel_job_chat_id)


async def notify_to_channel(_msg, _type='msg'):
    """消息通知至频道"""
    tg_channel_id = ""
    kk_channel_id = ""
    if _type == "msg":
        tg_channel_id = tg_c_chat_id
        kk_channel_id = kk_c_chat_id
    elif _type == "job":
        tg_channel_id = tg_c_job_id
        kk_channel_id = kk_c_job_id

    bots = get_bots()
    formatted = f"```\n{_msg}```"

    if notify_tg_bot_id and tg_channel_id:
        tg_bot = bots.get(notify_tg_bot_id)
        if tg_bot:
            try:
                await tg_bot.send_message(tg_channel_id, formatted)
            except Exception as e:
                logger.warning(f"tg频道通知消息失败: {e}")

    if notify_kk_bot_id and kk_channel_id:
        kook_bot = bots.get(notify_kk_bot_id)
        if kook_bot:
            try:
                await kook_bot.send_channel_msg(channel_id=kk_channel_id,
                                                message=Kook_MsgSeg.KMarkdown(formatted))
            except Exception as e:
                logger.warning(f"kook频道通知消息失败: {e}")


async def notify_to_private(platform: str, user_id: str, msg: str):
    """通知至私聊"""
    bot = None
    bots = get_bots()
    if platform == "QQ":
        for k, b in bots.items():
            if isinstance(b, QQ_Bot):
                bot = b
                break
    # tg平台
    if platform == "Telegram" and notify_tg_bot_id:
        tg_bot = bots.get(notify_tg_bot_id)
        if tg_bot:
            bot = tg_bot

    # kook平台
    elif platform == "Kaiheila" and notify_kk_bot_id:
        kook_bot = bots.get(notify_kk_bot_id)
        if kook_bot:
            bot = kook_bot

    # discord平台
    elif platform == "Discord":
        for k, b in bots.items():
            if isinstance(b, Dc_Bot):
                bot = b
                break

    if bot:
        # 发送私信
        await send_private_msg(bot, user_id, msg)


async def bot_mixed_send(bot: Bot, event: Event, message: str | bytes = "", file_name: str = "",
                         image_width: int = None,
                         skip_ad: bool = False, text_start: str = "", text_end: str = "") -> None:
    """混合发信函数  使用通用nso md模版
    主要是在bot_send函数基础上，自动判断qq平台是否通过md消息进行发送
    """
    user_id = event.get_user_id()
    if isinstance(bot, QQ_Bot) and plugin_config.splatoon3_qq_md_mode:
        if isinstance(event, QQ_C2CME):
            user_id = ""
        # 这里存在 /last ss 的情况，msg值实际为bytes
        await bot_send_nso_md(bot, event, message, user_id, image_width=image_width, skip_ad=skip_ad,
                              text_start=text_start,
                              text_end=text_end)
    else:
        await bot_send(bot, event, message, file_name=file_name, image_width=image_width, skip_ad=skip_ad)


async def bot_send(bot: Bot, event: Event, message: str | bytes = "", file_name="", image_width=None,
                   QQ_md=None, skip_ad=False, for_push=False):
    """综合发信函数
    如果为bytes模式时传递了filename,改为文件模式执行上传
    QQ_md的值应该为一个字典{"md_type":"last","user_id":"111"}
    """

    img_data = ''
    if isinstance(message, str):
        if message and message.strip().startswith('####'):
            width = 1000
            if image_width:
                width = image_width
            # 打工
            if 'W1 ' in message and 'duration: ' not in message:
                width = 720
            img_data = await md_to_pic(message, width=width, css_path=f'{DIR_RESOURCE}/md.css')
    if isinstance(message, bytes):
        # 图片数据
        img_data = message

    if img_data:
        if not QQ_md:
            await send_msg(bot, event, img_data, file_name=file_name, skip_ad=skip_ad, for_push=for_push)
        elif isinstance(bot, QQ_Bot) and QQ_md:
            # 需要图片的md消息
            md_type = QQ_md.get("md_type")
            user_id = QQ_md.get("user_id")
            text_start = QQ_md.get("text_start")
            text_end = QQ_md.get("text_end")
            if md_type:
                # 获取图片url
                url, image_size = await _get_image_url_and_size(img_data)
                # 根据不同type渲染不同md
                qq_md_msg = ""
                match md_type:
                    case "nso_general":
                        # nso查询通用的md
                        qq_md_msg = await nso_general_md(user_id, image_size=image_size, url=url, text_start=text_start,
                                                         text_end=text_end)
                    case "full_message_url":
                        # 全量消息确认
                        check_url = QQ_md.get("check_url")
                        qq_md_msg = await full_message_check_md(image_size=image_size, img_url=url, check_url=check_url)
                await _qq_bot_send_md(bot, event, qq_md_msg)

    else:
        # 下面为文字消息
        if isinstance(bot, QQ_Bot):
            message = message.replace("```", "").replace("\_", "_").strip().strip("`")
        await send_msg(bot, event, message, file_name=file_name, skip_ad=skip_ad, for_push=for_push)


async def bot_send_nso_md(bot: Bot, event: Event, message: str | bytes, user_id: str, image_width=None, skip_ad=False,
                          text_start="", text_end=""):
    """发送nso通用的 qq md消息"""
    qq_md = {"md_type": "nso_general",
             "user_id": user_id,
             "text_start": text_start,
             "text_end": text_end
             }
    await bot_send(bot, event, message, image_width=image_width, QQ_md=qq_md, skip_ad=skip_ad)


async def bot_send_full_message_check_md(bot: Bot, event: Event, message: str | bytes, check_url="", user_id: str = "",
                                         image_width=None, skip_ad=False,
                                         ):
    """发送nso通用的 qq md消息"""
    qq_md = {"md_type": "full_message_url",
             "user_id": user_id,
             "check_url": check_url,
             }
    await bot_send(bot, event, message, image_width=image_width, QQ_md=qq_md, skip_ad=skip_ad)


async def bot_send_login_md(bot: Bot, event: Event, user_id: str, check_session=False):
    """发送login md消息"""
    qq_msg = await login_md(user_id, check_session=check_session)
    await _qq_bot_send_md(bot, event, qq_msg)


async def bot_send_push_md(bot: Bot, event: Event, user_id: str, skip_ad=False):
    """发送push引流至kook的 qq md消息"""
    qq_msg = await push_md(user_id)
    await _qq_bot_send_md(bot, event, qq_msg)


async def bot_mixed_send_report(bot: Bot, event: Event, title: str, msg: str):
    """混合发送日报 函数
    主要是在bot_send函数基础上，自动判断qq平台是否通过md消息进行发送
    """
    user_id = event.get_user_id()
    if isinstance(bot, QQ_Bot) and plugin_config.splatoon3_qq_md_mode:
        if isinstance(event, QQ_C2CME):
            user_id = ""
        qq_msg = await report_md(user_id, title, msg)
        await _qq_bot_send_md(bot, event, qq_msg)
    else:
        await bot_send(bot, event, msg)


async def bot_mixed_send_admin_help(bot: Bot, event: Event, msg: str):
    """混合发送admin_help 函数
    主要是在bot_send函数基础上，自动判断qq平台是否通过md消息进行发送
    """
    user_id = event.get_user_id()
    if isinstance(bot, QQ_Bot) and plugin_config.splatoon3_qq_md_mode:
        if isinstance(event, QQ_C2CME):
            user_id = ""
        qq_msg = await admin_help_md(user_id)
        await _qq_bot_send_md(bot, event, qq_msg)
    else:
        await bot_send(bot, event, msg)


async def bot_send_new_user_added_md(bot: Bot, event: Event, user_id: str, title: str, msg: str, skip_ad=False):
    """发送nso菜单的二级按钮选项"""
    qq_msg = await new_user_added_md(user_id, title, msg)
    await _qq_bot_send_md(bot, event, qq_msg)


async def bot_send_more_nso_help_md(bot: Bot, event: Event, user_id: str, skip_ad=False):
    """发送nso菜单的二级按钮选项"""
    qq_msg = await more_nso_help_md(user_id)
    await _qq_bot_send_md(bot, event, qq_msg)


async def bot_send_login_url_md(bot: Bot, event: Event, url):
    """发送url md消息"""
    qq_msg = await c2c_login_md(url)
    await _qq_bot_send_md(bot, event, qq_msg)


def _split_discord_text(text: str, limit: int = 2000) -> list[str]:
    if len(text) <= limit:
        return [text]
    chunks: list[str] = []
    cur = ""
    for line in text.splitlines(keepends=True):
        if len(line) > limit:
            if cur:
                chunks.append(cur)
                cur = ""
            for i in range(0, len(line), limit):
                chunks.append(line[i:i + limit])
        elif len(cur) + len(line) > limit:
            chunks.append(cur)
            cur = line
        else:
            cur += line
    if cur:
        chunks.append(cur)
    return chunks


async def send_msg(bot: Bot, event: Event, msg: str | bytes, file_name="", skip_ad=False, for_push=False):
    """
    公用send_msg
    如果为bytes模式时传递了filename,改为文件模式执行上传
    """
    # 指定回复模式
    reply_mode = plugin_config.splatoon3_reply_mode
    ad_msg = "如果小鱿鱿帮助到了你，请帮忙去github仓库点个star吧~谢谢~\nhttps://github.com/Cypas/splatoon3-nso"

    if isinstance(msg, str):
        # 文字消息
        if not isinstance(bot, Kook_Bot):
            msg = msg.replace("```\n", "")
            msg = msg.replace("```", "")
        if isinstance(bot, V11_Bot):
            await bot.send(event, message=V11_MsgSeg.text(msg), reply_message=reply_mode)
        elif isinstance(bot, V12_Bot):
            await bot.send(event, message=V12_MsgSeg.text(msg), reply_message=reply_mode)
        elif isinstance(bot, Tg_Bot):
            if reply_mode:
                await bot.send(event, msg, reply_to_message_id=event.dict().get("message_id"))
            else:
                await bot.send(event, msg)
        elif isinstance(bot, Kook_Bot):
            await bot.send(event, message=Kook_MsgSeg.text(msg), reply_sender=reply_mode)
        elif isinstance(bot, QQ_Bot):
            # qq文本内不允许发链接
            if "stat.ink" in msg:
                msg = msg.replace("stat.ink", "stat点ink")
            try:
                message = QQ_MsgSeg.text(msg)
                if for_push:
                    # 判断是c2c私聊还是全量群聊
                    if isinstance(event, QQ_C2CME):
                        # qq私聊转主动消息
                        await bot.send_to_c2c(
                            openid=event.author.id,
                            message=message
                        )
                    if type(event) == QQ_GME:
                        # qq全量群内要推送消息，需要专门转主动消息
                        await bot.send_to_group(
                            group_openid=event.group_openid,
                            message=message,
                            msg_id="",
                        )
                else:
                    await bot.send(event, message=message)
            except QQ_ActionFailed as e:
                if "消息被去重" in str(e):
                    pass
                if "主动消息失败" in str(e) and for_push:
                    if isinstance(event, QQ_C2CME):
                        msg = "请点击小鱿鱿头像，进入机器人权限设置，将'允许主动发送消息'开关打开，若找不到此开关按钮，请更新最新版手机qq"
                    elif type(event) == QQ_GME:
                        msg = "群内未允许小鱿鱿主动发送消息，请发送 /免艾特申请 并根据帮助提示启用小鱿鱿主动消息权限"
                    await bot.send(event, message=msg)
                else:
                    logger.warning(f"QQ send msg error: {e}")
        elif isinstance(bot, Dc_Bot):
            try:
                for idx, chunk in enumerate(_split_discord_text(msg)):
                    await bot.send(event, message=Dc_MsgSeg.text(chunk),
                                   reply_message=reply_mode if idx == 0 else False)
            except Exception as e:
                logger.warning(f"Discord send msg error: {e}")

    elif isinstance(msg, bytes):
        # 图片
        img = msg
        if isinstance(bot, V11_Bot):
            try:
                await bot.send(event, message=V11_MsgSeg.image(file=img, cache=False), reply_message=reply_mode)
            except Exception as e:
                logger.warning(f"V11_Bot send error: {e}")
        elif isinstance(bot, V12_Bot):
            # onebot12协议需要先上传文件获取file_id后才能发送图片
            try:
                up_file_name = file_name if file_name else "temp.png"
                resp = await bot.upload_file(type="data", name=up_file_name, data=img)
                file_id = resp["file_id"]
                if file_id:
                    if not file_name:
                        await bot.send(event, message=V12_MsgSeg.image(file_id=file_id), reply_message=reply_mode)
                    else:
                        await bot.send(event, message=V12_MsgSeg.file(file_id=file_id), reply_message=reply_mode)
            except Exception as e:
                logger.warning(f"V12_Bot send error: {e}")
        elif isinstance(bot, Tg_Bot):
            reply_to_message_id = event.dict().get("message_id") if reply_mode else None
            if not file_name:
                await bot.send(event, Tg_File.photo(img), reply_to_message_id=reply_to_message_id)
            else:
                await bot.send(event, Tg_File.document((file_name, img)), reply_to_message_id=reply_to_message_id)
        elif isinstance(bot, Kook_Bot):
            url = await bot.upload_file(img, filename=file_name)
            # logger.info("url:" + url)
            if not file_name:
                await bot.send(event, Kook_MsgSeg.image(file_key=url), reply_sender=reply_mode)
            else:
                await bot.send(event, Kook_MsgSeg.file(file_key=url, title=file_name), reply_sender=reply_mode)
        elif isinstance(bot, QQ_Bot):
            try:
                url, image_size = await _get_image_url_and_size(img)
                message = QQ_MsgSeg.image(url)
                # logger.info("url:" + url)
                if url:
                    if for_push:
                        # 判断是c2c私聊还是全量群聊
                        if isinstance(event, QQ_C2CME):
                            # qq私聊转主动消息
                            await bot.send_to_c2c(
                                openid=event.author.id,
                                message=message,
                                msg_id="",
                            )
                        if type(event) == QQ_GME:
                            # qq全量群内要推送消息，需要专门转主动消息
                            await bot.send_to_group(
                                group_openid=event.group_openid,
                                message=message,
                                msg_id="",
                            )
                    else:
                        await bot.send(event, message=message)
                elif isinstance(event, (QQ_C2CME, QQ_GME)):
                    # 未配置cos或kook图床时，私聊/群聊通过qq分片上传发送图片
                    await _qq_send_image_chunked(bot, event, img, for_push)
                else:
                    # 未配置图床时，频道消息通过频道接口直接上传图片
                    await bot.send(event, message=QQ_MsgSeg.file_image(img))
            except QQ_ActionFailed as e:
                if "消息被去重" in str(e):
                    pass
                if "主动消息失败" in str(e) and for_push:
                    if isinstance(event, QQ_C2CME):
                        msg = "请点击小鱿鱿头像，进入机器人权限设置，将'允许主动发送消息'开关打开，若找不到此开关按钮，请更新最新版手机qq"
                    elif type(event) == QQ_GME:
                        msg = "群内未允许小鱿鱿主动发送消息，请发送 /免艾特申请 并根据帮助提示启用小鱿鱿主动消息权限"
                    await bot.send(event, message=msg)
                else:
                    logger.warning(f"QQ send msg error: {e}")
        elif isinstance(bot, Dc_Bot):
            try:
                up_file_name = file_name if file_name else "temp.png"
                await bot.send(event, message=Dc_MsgSeg.attachment(file=up_file_name, content=img),
                               reply_message=reply_mode)
            except Exception as e:
                logger.warning(f"Discord send attachment error: {e}")

    if not skip_ad and trigger_with_probability():
        if isinstance(bot, QQ_Bot):
            ad_msg = ad_msg.replace(".", "点")
        await send_msg(bot, event, ad_msg, skip_ad=True)


async def send_channel_msg(bot: Bot, source_id, msg: str | bytes):
    """公用发送频道消息"""
    if isinstance(msg, str):
        # 文字消息
        if isinstance(bot, Kook_Bot):
            await bot.send_channel_msg(channel_id=source_id, message=Kook_MsgSeg.text(msg))
        elif isinstance(bot, QQ_Bot):
            try:
                await bot.send_to_channel(channel_id=source_id, message=QQ_MsgSeg.text(msg))
            except QQ_AuditException as e:
                logger.warning(f"主动消息审核结果为{e.__dict__}")
            except QQ_ActionFailed as e:
                logger.warning(f"主动消息发送失败，api操作结果为{e.__dict__}")
        elif isinstance(bot, Tg_Bot):
            await bot.send_message(chat_id=source_id, text=msg)
        elif isinstance(bot, Dc_Bot):
            try:
                for chunk in _split_discord_text(msg):
                    await bot.send_to(channel_id=source_id, message=Dc_MsgSeg.text(chunk))
            except Exception as e:
                logger.warning(f"Discord send channel msg error: {e}")
    elif isinstance(msg, bytes):
        # 图片
        img = msg
        if isinstance(bot, Kook_Bot):
            url = await bot.upload_file(img)
            await bot.send_channel_msg(channel_id=source_id, message=Kook_MsgSeg.image(url))
        elif isinstance(bot, QQ_Bot):
            try:
                await bot.send_to_channel(channel_id=source_id, message=QQ_MsgSeg.file_image(img))
            except QQ_AuditException as e:
                logger.warning(f"主动消息审核结果为{e.__dict__}")
            except QQ_ActionFailed as e:
                logger.warning(f"主动消息发送失败，api操作结果为{e.__dict__}")
        elif isinstance(bot, Tg_Bot):
            await bot.send_photo(source_id, img)
        elif isinstance(bot, Dc_Bot):
            try:
                await bot.send_to(channel_id=source_id,
                                  message=Dc_MsgSeg.attachment(file="temp.png", content=img))
            except Exception as e:
                logger.warning(f"Discord send channel attachment error: {e}")


async def send_private_msg(bot: Bot, source_id, msg: str | bytes, event=None):
    """公用发送私聊消息"""
    if isinstance(msg, str):
        # 文字消息
        if isinstance(bot, Kook_Bot):
            await bot.send_private_msg(user_id=source_id, message=Kook_MsgSeg.text(msg))
        elif isinstance(bot, QQ_Bot):
            msg = msg.replace("```", "")
            if "stat.ink" in msg:
                msg = msg.replace("stat.ink", "stat点ink")
            try:
                # 只允许主动的c2c消息
                await bot.send_to_c2c(openid=source_id, message=msg)
            except QQ_AuditException as e:
                logger.warning(f"主动消息审核结果为{e.__dict__}")
            except QQ_ActionFailed as e:
                logger.warning(f"主动消息发送失败，api操作结果为{e.__dict__}")
        elif isinstance(bot, Tg_Bot):
            await bot.send_message(chat_id=source_id, text=msg)
        elif isinstance(bot, Dc_Bot):
            try:
                channel = await bot.create_DM(recipient_id=source_id)
                for chunk in _split_discord_text(msg):
                    await bot.send_to(channel_id=channel.id, message=Dc_MsgSeg.text(chunk))
            except Exception as e:
                logger.warning(f"Discord send private msg error: {e}")

    elif isinstance(msg, bytes):
        # 图片
        img = msg
        if isinstance(bot, Kook_Bot):
            url = await bot.upload_file(img)
            await bot.send_private_msg(user_id=source_id, message=Kook_MsgSeg.image(url))
        elif isinstance(bot, QQ_Bot):
            try:
                url, image_size = await _get_image_url_and_size(img)
                # 只允许主动的c2c消息
                if url:
                    await bot.send_to_c2c(openid=source_id, message=QQ_MsgSeg.image(url))
                else:
                    # 未配置cos或kook图床时，通过qq分片上传发送图片
                    media = await _qq_upload_image(bot, img, openid=source_id)
                    await bot.post_c2c_messages(openid=source_id, msg_type=7, media=media)
            except QQ_AuditException as e:
                logger.warning(f"主动消息审核结果为{e.__dict__}")
            except QQ_ActionFailed as e:
                logger.warning(f"主动消息发送失败，api操作结果为{e.__dict__}")
        elif isinstance(bot, Tg_Bot):
            await bot.send_photo(source_id, img)
        elif isinstance(bot, Dc_Bot):
            try:
                channel = await bot.create_DM(recipient_id=source_id)
                await bot.send_to(channel_id=channel.id,
                                  message=Dc_MsgSeg.attachment(file="temp.png", content=img))
            except Exception as e:
                logger.warning(f"Discord send private attachment error: {e}")


async def _qq_bot_send_md(bot: QQ_Bot, event: Event, qq_md):
    """提供给其他qqmd消息含去重处理的发md消息函数"""
    try:
        await bot.send(event, qq_md)
    except QQ_ActionFailed as e:
        if "消息被去重" in str(e):
            pass
        else:
            logger.warning(f"QQ send msg error: {e}")


async def _qq_upload_image(bot: QQ_Bot, img: bytes, openid: str = "", group_openid: str = "") -> Media:
    """通过qq分片上传图片，返回可用于发送消息的media（c2c私聊传openid，群聊传group_openid）

    adapter 只在文件大于10MB时才自动走分片上传，这里直接调用分片接口，避免旧富媒体接口约2s的上传超时
    """
    start = time.monotonic()
    if openid:
        scene = "c2c"
        upload = await bot.post_c2c_upload(
            openid=openid, file_type=1, file_name="image.png", file_data=img, srv_send_msg=False
        )
    else:
        scene = "group"
        upload = await bot.post_group_upload(
            group_openid=group_openid, file_type=1, file_name="image.png", file_data=img, srv_send_msg=False
        )
    logger.info(f"qq {scene}分片上传图片 {len(img) / 1024:.0f}KB，用时 {time.monotonic() - start:.2f}s")
    return Media(file_info=upload.file_info)


async def _qq_send_image_chunked(bot: QQ_Bot, event: Event, img: bytes, for_push: bool):
    """通过qq分片上传发送图片（c2c私聊、群聊）"""
    if isinstance(event, QQ_C2CME):
        openid = event.author.id
        media = await _qq_upload_image(bot, img, openid=openid)
        if for_push:
            # qq私聊转主动消息
            await bot.post_c2c_messages(openid=openid, msg_type=7, media=media, msg_id="")
        else:
            event._reply_seq += 1
            await bot.post_c2c_messages(
                openid=openid, msg_type=7, media=media, msg_id=event.id, msg_seq=event._reply_seq
            )
    elif isinstance(event, QQ_GME):
        if for_push and type(event) != QQ_GME:
            # 与原逻辑一致：仅全量群内推送转主动消息
            return
        group_openid = event.group_openid
        media = await _qq_upload_image(bot, img, group_openid=group_openid)
        if for_push:
            # qq全量群内要推送消息，需要专门转主动消息
            await bot.post_group_messages(group_openid=group_openid, msg_type=7, media=media, msg_id="")
        else:
            event._reply_seq += 1
            await bot.post_group_messages(
                group_openid=group_openid, msg_type=7, media=media, msg_id=event.id, msg_seq=event._reply_seq
            )


async def _get_image_url_and_size(img_data: bytes) -> tuple[str, tuple[int, int]]:
    """通过cos图床或kook图床获取图片url"""
    url = ""
    image_size = (300, 300)
    # 优先使用腾讯cos上传
    if plugin_config.splatoon3_cos_config.enabled and cos_uploader.client is not None:
        url, image_size = cos_upload_file(img_data)
        if url:
            return url, image_size
        else:
            logger.warning("腾讯cos上传失败，使用kook上传")

    # 使用kook的接口传图片
    kook_bot = None
    bots = nonebot.get_bots()
    for k, b in bots.items():
        if isinstance(b, Kook_Bot):
            kook_bot = b
            break
    if kook_bot is not None:
        # 使用kook的接口传图片
        url = await kook_bot.upload_file(img_data)
        image_size = get_image_size(img_data)
        if url:
            channel_id = plugin_config.splatoon3_kk_channel_waste_chat_id
            await kook_bot.send_channel_msg(
                channel_id=channel_id, message=Kook_MsgSeg.image(url)
            )
    return url, image_size
