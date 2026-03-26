# import argparse
import time
import asyncio
import os
import pymysql
import traceback  
import redis
from pathlib import Path
from conf import BASE_DIR,BASE_PATH,MYSQL_CONF,REDIS_CONF
from datetime import datetime
from playwright.sync_api import sync_playwright
from tencent_uploader.main import TencentVideo
from douyin_uploader.main import DouYinVideo
from ks_uploader.main import KuaiShouVideo
from requests import RequestException
from xhs import XhsClient,exception as xhs_exception
from xhs_uploader.main import upload_xhs_video,sign
from utils.files_times import get_data_hashtags

# parser = argparse.ArgumentParser(description='这是一个上传视频的脚本。') 
# parser.add_argument('type', type=int, default=1, help='登录类型:1:抖音;2:视频号;3:小红书;4:快手')
# args = parser.parse_args()
# type = args.type
error_num = 1

def debug_log(message, **kwargs):
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    detail = " | ".join([f"{key}={value}" for key, value in kwargs.items()])
    if detail:
        print(f"[{now}] [publish_video_queue] {message} | {detail}")
    else:
        print(f"[{now}] [publish_video_queue] {message}")

def cache_delete(key:str)->None:
    if REDIS_CONF["password"]:
        redis_client = redis.Redis(host=REDIS_CONF["host"], port=REDIS_CONF["port"], db=REDIS_CONF["select_db"],password=REDIS_CONF["password"])
    else:
        redis_client = redis.Redis(host=REDIS_CONF["host"], port=REDIS_CONF["port"], db=REDIS_CONF["select_db"])
    redis_client.delete(key)

def get_file_absolute_path(path:str):
    all_path = f"{BASE_PATH}{path}"
    return all_path

def deleteFile(account_file,type,account_uid,account_third_id):
    debug_log("准备删除账号文件", account_file=account_file, type=type, account_uid=account_uid, account_third_id=account_third_id)
    if os.path.exists(account_file):
        try:
            os.remove(account_file)  
            if type == 1:
                cache_delete(f"douyin_login_status_third_{account_uid}_{account_third_id}")
            elif type == 2:
                cache_delete(f"tencent_login_status_third_{account_uid}_{account_third_id}")
            elif type == 3:
                cache_delete(f"xhs_login_status_third_{account_uid}_{account_third_id}")
            elif type == 4:
                cache_delete(f"ks_login_status_third_{account_uid}_{account_third_id}")
            debug_log("账号文件已成功删除", account_file=account_file)
        except OSError as e:  
            debug_log("删除文件时出错", account_file=account_file, error=e)
            return False
        return True
# 抖音cookie校验
def douyin_cookie_auth(account_file,type,account_uid,account_third_id):
    if not os.path.exists(account_file):
        debug_log("抖音 cookie 文件不存在", account_file=account_file)
        return False
    debug_log("开始校验抖音 cookie", account_file=account_file, account_uid=account_uid, account_third_id=account_third_id)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True)
        context = browser.new_context(storage_state=account_file)
        # 创建一个新的页面
        page =context.new_page()
        # 访问指定的 URL
        page.goto("https://creator.douyin.com/creator-micro/content/upload")
        try:
            page.wait_for_selector("div:text('我是创作者')", timeout=5000)  # 等待5秒
            debug_log("抖音 cookie 已失效", account_file=account_file)
            #失效直接删除json文件
            deleteFile(account_file,type,account_uid,account_third_id)
            context.close()
            browser.close()
            playwright.stop()
            return False
        except:
            debug_log("抖音 cookie 有效", account_file=account_file)
            context.close()
            browser.close()
            playwright.stop()
            return True
# 快手cookie校验
def ks_cookie_auth(account_file,type,account_uid,account_third_id):
    if not os.path.exists(account_file):
        debug_log("快手 cookie 文件不存在", account_file=account_file)
        return False
    debug_log("开始校验快手 cookie", account_file=account_file, account_uid=account_uid, account_third_id=account_third_id)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True)
        context = browser.new_context(storage_state=account_file)
        # 创建一个新的页面
        page =context.new_page()
        # 访问指定的 URL
        page.goto("https://cp.kuaishou.com/profile")
        try:
            page.wait_for_selector("a.item:has-text('机构入驻')", timeout=5000)
            debug_log("快手 cookie 已失效", account_file=account_file)
            #失效直接删除json文件
            deleteFile(account_file,type,account_uid,account_third_id)
            context.close()
            browser.close()
            playwright.stop()
            return False
        except:
            debug_log("快手 cookie 有效", account_file=account_file)
            context.close()
            browser.close()
            playwright.stop()
            return True

# 腾讯视频号cookie校验
def tencent_cookie_auth(account_file,type,account_uid,account_third_id):
    if not os.path.exists(account_file):
        debug_log("腾讯 cookie 文件不存在", account_file=account_file)
        return False
    debug_log("开始校验腾讯 cookie", account_file=account_file, account_uid=account_uid, account_third_id=account_third_id)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True)
        context = browser.new_context(storage_state=account_file)
        # 创建一个新的页面
        page = context.new_page()
        # 访问指定的 URL
        page.goto("https://channels.weixin.qq.com/platform/post/create")
        try:
            page.wait_for_selector('div.title-name:has-text("视频号小店")', timeout=5000)  # 等待5秒
            debug_log("腾讯 cookie 已失效", account_file=account_file)
            #失效直接删除json文件
            deleteFile(account_file,type,account_uid,account_third_id)
            context.close()
            browser.close()
            playwright.stop()
            return False
        except:
            debug_log("腾讯 cookie 有效", account_file=account_file)
            context.close()
            browser.close()
            playwright.stop()
            return True

# 小红书cookie校验
def xhs_cookie_auth(account_file,type,account_uid,account_third_id):
    if not os.path.exists(account_file):
        debug_log("小红书 cookie 文件不存在", account_file=account_file)
        return False
    debug_log("开始校验小红书 cookie", account_file=account_file, account_uid=account_uid, account_third_id=account_third_id)
    with open(account_file, 'r') as file:  
        # 读取文件内容  
        cookie = file.read()
    try:
        xhs_client = XhsClient(cookie, sign=sign)
        info_res = xhs_client.get_self_info()
        if not info_res:
           debug_log("小红书 cookie 校验失败，未获取到用户信息", account_file=account_file)
           deleteFile(account_file,type,account_uid,account_third_id)
           return False
        else:
           debug_log("小红书 cookie 有效", account_file=account_file)
           return True
    except RequestException as err:
        debug_log("小红书 cookie 校验异常(RequestException)", account_file=account_file, error=err)
        deleteFile(account_file,type,account_uid,account_third_id)
        return False
    except xhs_exception as err:
        debug_log("小红书 cookie 校验异常(xhs_exception)", account_file=account_file, error=err)
        deleteFile(account_file,type,account_uid,account_third_id)
        return False
    except BaseException as err:
        debug_log("小红书 cookie 校验异常(BaseException)", account_file=account_file, error=err)
        deleteFile(account_file,type,account_uid,account_third_id)
        return False


# 创建mysql连接 TODO 待优化
db_connector = pymysql.connect(
    host=MYSQL_CONF['host'],
    port=MYSQL_CONF['port'],
    user=MYSQL_CONF['username'],
    password=MYSQL_CONF['password'],
    database=MYSQL_CONF['database'],
    autocommit=MYSQL_CONF['auto_commit'],
)

def publishSuccess(mycursor,queue_id,status):
     # 数据库更新为失败
     debug_log("更新发布任务状态为成功", queue_id=queue_id, status=status)
     mycursor.execute(f"UPDATE mx_publish_task_video_queue SET status={status} WHERE id={queue_id}")
     # 父级的任务表增加一次失败次数fail_num+1
     # mycursor.execute(f"UPDATE mx_publish_task_queue SET publish_num=publish_num+1 WHERE id={task_queue_id}")


def publishFail(mycursor,queue_id,status):
     # 数据库更新为失败
     debug_log("更新发布任务状态为失败/异常", queue_id=queue_id, status=status)
     mycursor.execute(f"UPDATE mx_publish_task_video_queue SET status={status} WHERE id={queue_id}")
     # 父级的任务表增加一次失败次数fail_num+1
     # mycursor.execute(f"UPDATE mx_publish_task_queue SET fail_num=fail_num+1 WHERE id={task_queue_id}")
#查询数据库处理
while True:
    try: 
        with db_connector.cursor() as mycursor: 
            # 执行查询语句  
            mycursor.execute("SELECT id,uid,type,account_info_id,title,tags,preview,path,url,location,publish_date FROM mx_publish_task_video_queue WHERE status=0")  
            # 获取查询结果
            rows = mycursor.fetchall()
            debug_log("执行一次查询", pending_count=len(rows), error_num=error_num)
            for x in rows:
                debug_log("开始处理队列数据", queue_id=x[0], uid=x[1], type=x[2], account_info_id=x[3], title=x[4])
                queue_id = x[0]
                uid = x[1]
                type = x[2]
                account_info_id = x[3]
                video_title = x[4]
                video_description = ''
                video_tags = x[5]
                video_preview = x[6]
                video_path = x[7]
                location = x[9] if x[9] else "重庆市"
                publish_date = x[10]
                debug_log("提取到任务信息", queue_id=queue_id, video_title=video_title, video_preview=video_preview, video_path=video_path, location=location, publish_date=publish_date)
                #task_queue_id = x[11]
                # 更新数据
                debug_log("准备更新任务状态为处理中", queue_id=queue_id, status=1)
                mycursor.execute(f"UPDATE mx_publish_task_video_queue SET status=1 WHERE id={queue_id}") 
                # 查询第三方登录用户表
                mycursor.execute("SELECT id,uid,account_id FROM mx_account_info WHERE id="f"{account_info_id}") 
                account_info = mycursor.fetchone()
                debug_log("查询账号信息完成", queue_id=queue_id, account_info=account_info)
                account_uid = account_info[1]
                account_third_id = account_info[2]
                try:
                    if type == 1:
                        account_file = Path(BASE_DIR / "douyin_uploader"/"account"/ f"{account_uid}_{account_third_id}_account.json")
                        debug_log("识别为抖音任务", queue_id=queue_id, account_file=account_file)
                        if douyin_cookie_auth(account_file,type,account_uid,account_third_id) == False:
                            # 登录失效将队列status改为4，相当于告诉用户重新登陆
                            debug_log("抖音 cookie 无效，任务改为待重新登录", queue_id=queue_id)
                            publishFail(mycursor,queue_id,4)
                            # 继续循环
                            continue
                    elif type == 2:
                        account_file = Path(BASE_DIR / "tencent_uploader"/"account"/ f"{account_uid}_{account_third_id}_account.json")
                        debug_log("识别为腾讯视频号任务", queue_id=queue_id, account_file=account_file)
                        if tencent_cookie_auth(account_file,type,account_uid,account_third_id) == False:
                            # 登录失效将队列status改为4，相当于告诉用户重新登陆
                            debug_log("腾讯 cookie 无效，任务改为待重新登录", queue_id=queue_id)
                            publishFail(mycursor,queue_id,4)
                            # 继续循环
                            continue
                    elif type == 3:
                        account_file = Path(BASE_DIR / "xhs_uploader"/"account"/ f"{account_uid}_{account_third_id}_account.json")
                        debug_log("识别为小红书任务", queue_id=queue_id, account_file=account_file)
                        if xhs_cookie_auth(account_file,type,account_uid,account_third_id) == False:
                            # 登录失效将队列status改为4，相当于告诉用户重新登陆
                            debug_log("小红书 cookie 无效，任务改为待重新登录", queue_id=queue_id)
                            publishFail(mycursor,queue_id,4)
                            # 继续循环
                            continue
                    elif type == 4:
                        account_file = Path(BASE_DIR / "ks_uploader"/"account"/ f"{account_uid}_{account_third_id}_account.json")
                        debug_log("识别为快手任务", queue_id=queue_id, account_file=account_file)
                        if ks_cookie_auth(account_file,type,account_uid,account_third_id) == False:
                            # 登录失效将队列status改为4，相当于告诉用户重新登陆
                            debug_log("快手 cookie 无效，任务改为待重新登录", queue_id=queue_id)
                            publishFail(mycursor,queue_id,4)
                            # 继续循环
                            continue
                    else:
                        # 类型不对直接改为失败
                        debug_log("未知任务类型，直接标记失败", queue_id=queue_id, type=type)
                        publishFail(mycursor,queue_id,3)
                        continue
                except Exception as err:
                    # cookie认证报错，将任务改为失败后跳过
                    publishFail(mycursor,queue_id,3) 
                    debug_log("cookie 校验流程异常", queue_id=queue_id, error=err)
                    traceback.print_exc()
                    error_num+=1 
                    # 继续循环
                    continue
                if publish_date:
                    publish_datetimes = datetime.strptime(publish_date, "%Y-%m-%d %H:%M:%S")
                else:
                    publish_datetimes = 0
                debug_log("准备执行上传", queue_id=queue_id, type=type, publish_datetimes=publish_datetimes, location=location)
                if type == 1:
                    debug_log("开始执行抖音上传", queue_id=queue_id)
                    app = DouYinVideo(video_title,get_file_absolute_path(video_path),get_file_absolute_path(video_preview), 
                    get_data_hashtags(video_tags),publish_datetimes,
                    account_file,location)
                    asyncio.run(app.main(), debug=False) 
                    # 没问题改为成功
                    debug_log("抖音上传执行结束", queue_id=queue_id)
                    publishSuccess(mycursor,queue_id,2)  
                elif type == 2:
                    debug_log("开始执行腾讯视频号上传", queue_id=queue_id)
                    app = TencentVideo(video_title,get_file_absolute_path(video_path),get_file_absolute_path(video_preview),
                    get_data_hashtags(video_tags),publish_datetimes,
                    account_file,location)
                    asyncio.run(app.main(), debug=False) 
                    # 没问题改为成功
                    debug_log("腾讯视频号上传执行结束", queue_id=queue_id)
                    publishSuccess(mycursor,queue_id,2)
                elif type == 3:
                    # 小红书需要有封面图
                    debug_log("开始执行小红书上传", queue_id=queue_id)
                    upload_res = upload_xhs_video(video_title,get_file_absolute_path(video_path),
                    get_data_hashtags(video_tags),publish_date,video_description,
                    get_file_absolute_path(video_preview),account_file)
                    if upload_res:
                        # 没问题改为成功
                        debug_log("小红书上传成功", queue_id=queue_id)
                        publishSuccess(mycursor,queue_id,2)
                    else:
                        # 失败改数据库为失败
                        debug_log("小红书上传返回失败", queue_id=queue_id)
                        publishFail(mycursor,queue_id,3)
                elif type == 4:
                    # 快手视频上传
                    debug_log("开始执行快手上传", queue_id=queue_id)
                    app = KuaiShouVideo(video_title,get_file_absolute_path(video_path),get_file_absolute_path(video_preview),
                    get_data_hashtags(video_tags),publish_datetimes,
                    account_file,location)
                    asyncio.run(app.main(), debug=False) 
                    # 没问题改为成功
                    debug_log("快手上传执行结束", queue_id=queue_id)
                    publishSuccess(mycursor,queue_id,2)  
                else:
                    debug_log("上传阶段发现未知任务类型", queue_id=queue_id, type=type)
                    publishFail(mycursor,queue_id,3) 
    except RequestException as err:
        # 更新为失败
        publishFail(mycursor,queue_id,3)
        debug_log("主循环捕获 RequestException", queue_id=queue_id if 'queue_id' in locals() else None, error=err)
        traceback.print_exc()
        error_num+=1
    except pymysql.MySQLError as err:
        # 更新为失败
        publishFail(mycursor,queue_id,3)  
        debug_log("主循环捕获 MySQL 异常", queue_id=queue_id if 'queue_id' in locals() else None, error=err)
        traceback.print_exc()
        error_num+=1
    except BaseException as err:
        # 更新为失败
        publishFail(mycursor,queue_id,3)  
        error_num+=1
        debug_log("主循环捕获 BaseException", queue_id=queue_id if 'queue_id' in locals() else None, error=err)
        traceback.print_exc()
    except:
        # 任何其他异常更新为失败
        publishFail(mycursor,queue_id,3)  
        error_num+=1
        debug_log("主循环捕获未知异常", queue_id=queue_id if 'queue_id' in locals() else None)
        traceback.print_exc()
    #错误超过10次则退出脚本
    if error_num > 10:
        debug_log("错误次数超过限制，脚本退出", error_num=error_num)
        break
    debug_log("本轮处理结束，休眠5秒", error_num=error_num)
    time.sleep(5)
db_connector.close()
