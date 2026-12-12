import copy
import json
import os
from typing import Any, Coroutine

from sqlalchemy import text, Row

from .db_sqlite import DBSession, TempImageTable, DIR_TEMP_IMAGE
from ..utils import init_path, get_file_url

# 插件数据全部变量提供静态读写
plugin_data = {}


class GlobalUserInfo:
    """全局公用用户类"""

    def __init__(self, **kwargs):
        self.db_id = kwargs.get('db_id', None)
        self.platform = kwargs.get('platform', None)
        self.user_id = kwargs.get('user_id', None)
        self.user_name = kwargs.get('user_name', None)
        self.session_token = kwargs.get('session_token', None)
        self.g_token = kwargs.get('g_token', None)
        self.bullet_token = kwargs.get('bullet_token', None)
        self.access_token = kwargs.get('access_token', None)
        self.game_name = kwargs.get('game_name', None)
        self.game_sp_id = kwargs.get('game_sp_id', None)
        self.push = kwargs.get('push', 0)
        self.export_seed = kwargs.get('export_seed', 0)
        self.push_cnt = kwargs.get('push_cnt', 0)
        self.cmd_cnt = kwargs.get('cmd_cnt', 0)
        self.user_agreement = kwargs.get('user_agreement', 0)
        self.stat_key = kwargs.get('stat_key', None)
        self.ns_name = kwargs.get('ns_name', None)
        self.ns_friend_code = kwargs.get('ns_friend_code', None)
        self.nsa_id = kwargs.get('nsa_id', None)
        self.first_play_time = kwargs.get('first_play_time', None)
        self.last_play_time = kwargs.get('last_play_time', None)
        self.next_report_run_time = kwargs.get('next_report_run_time', None)
        self.last_cmd_time = kwargs.get('last_cmd_time', None)
        # self.req_client = kwargs.get('req_client', None)


async def model_get_or_set_temp_image(_type, name: str, link=None, force=False) -> TempImageTable | None | Any:
    """获取或设置缓存图片"""
    if not name:
        return None
    session = DBSession()
    name = name.replace("/", "-")
    row: TempImageTable = get_insert_or_update_obj(TempImageTable, {"type": _type, "name": name})

    download_flag: bool = False
    temp_image = TempImageTable()
    if row:
        cached_path = f"{DIR_TEMP_IMAGE}/{_type}/{row.file_name}" if row.file_name else ""
        file_missing = not cached_path or not os.path.isfile(cached_path) or os.path.getsize(cached_path) <= 200
        # 判断是否是用户图像缓存，并比对缓存数据是否需要更新，以及本地缓存文件是否存在
        if (link and row.type in (
                "friend_icon", 'ns_friend_icon', 'my_icon',
                'my_icon_by_nsa_id') and row.link != link) or file_missing:
            download_flag = True
        else:
            temp_image = row
    else:
        download_flag = True
    if force:
        download_flag = True
    effective_link = link or (row.link if row else None)
    if download_flag and effective_link:
        # 通过url下载图片储存至本地
        image_data = await get_file_url(effective_link)
        file_name = ""
        # 1024 bytes长度 = 1k
        if image_data and len(image_data) > 200:
            # 创建文件夹
            init_path(f"{DIR_TEMP_IMAGE}")
            init_path(f"{DIR_TEMP_IMAGE}/{_type}")

            file_name = f"{name}.png"
            with open(f"{DIR_TEMP_IMAGE}/{_type}/{file_name}", "wb") as f:
                f.write(image_data)
        temp_image = get_insert_or_update_obj(TempImageTable, {"type": _type, "name": name}, type=_type, name=name,
                                              link=effective_link,
                                              file_name=file_name)

        # 将复制值传给orm,session提交后，获取的数据会失效，无法作为值进行返回，这里必须深度复制
        session.add(copy.deepcopy(temp_image))
    session.commit()
    session.close()
    return temp_image


def get_insert_or_update_obj(cls, filter_dict, **kw):
    """ 获取插入或更新对象
    cls:            Model 类名
    filter_dict:      filter的参数.eg:{"name"="嘤嘤嘤"}
    **kw:           【属性、值】字典,用于构建新实例，或修改存在的记录
    """
    session = DBSession()
    query = session.query(cls)
    # 拼装全部筛选条件
    if len(filter_dict) > 0:
        for k, v in filter_dict.items():
            query = query.filter(text(str(k) + "='" + str(v) + "'"))
            # query.filter_by()
        row = query.first()
    else:
        # 没有提供筛选
        row = None
    if not row and len(kw) > 0:
        # 创建新对象
        res = cls()
    else:
        res = row

    for k, v in kw.items():
        if hasattr(res, k):
            setattr(res, k, v)
    session.close()
    return res


async def get_or_set_plugin_data(key, value=None):
    """获取或设置插件数据"""
    from nonebot import require
    require("nonebot_plugin_datastore")
    from nonebot_plugin_datastore import get_plugin_data

    global plugin_data
    if value is None:
        # 读取配置
        value = await get_plugin_data("sp3_xyy_bot").config.get(key)
        plugin_data[key] = value
    else:
        # 存储配置
        await get_plugin_data("sp3_xyy_bot").config.set(key, value)
        plugin_data[key] = value
    return value


async def get_blacklist_msg_id():
    """使用插件数据获取黑名单msg_id列表"""
    key = "xyy_blacklist_msg_id"
    black_str = await get_or_set_plugin_data(key)
    if not black_str:
        return []
    black_l = json.loads(black_str)
    return black_l


async def add_blacklist_msg_id(msg_id: str):
    """添加黑名单用户列表"""
    key = "xyy_blacklist_msg_id"
    black_l = await get_blacklist_msg_id()
    black_l.append(msg_id)
    black_str = json.dumps(black_l)
    await get_or_set_plugin_data(key, black_str)


async def del_blacklist_msg_id(msg_id: str):
    """删除黑名单用户"""
    key = "xyy_blacklist_msg_id"
    black_l = await get_blacklist_msg_id()
    while msg_id in black_l:
        black_l.remove(msg_id)
    black_str = json.dumps(black_l)
    await get_or_set_plugin_data(key, black_str)
