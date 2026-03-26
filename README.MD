# matrix
matrix是**视频矩阵内容分发系统**的脚本代码，基于python，旨在借助playwright实现自动化发布视频到抖音、快手、视频号、小红书等各个社交媒体平台

# 注意

- 该项目仅作为个人学习使用，请勿用于非法用途。一切违法行为后果自负

## 版本要求
 
- Python 3.8 or higher.（作者用的是Python 3.12+）
- Windows 10+, Windows Server 2016+ or Windows Subsystem for Linux (WSL).
- MacOS 12 Monterey, MacOS 13 Ventura, or MacOS 14 Sonoma.
- Debian 11, Debian 12, Ubuntu 20.04 or Ubuntu 22.04.

## 💡Feature
- 目前支持的中国主流社交媒体平台：
  - 抖音
  - 视频号
  - 小红书
  - 快手

- 登录(脚本)
- 自动上传(脚本)
- cookie 管理(file)
- 国外平台proxy 设置（todo)
- 多线程上传（todo)
- slack 推送（todo)


# 💾Installation
```
pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple
playwright install chromium
```

# 使用方法

## 个人业务场景示例：视频号完整使用流程

下面补充一个**个人自用**的业务场景，方便直接落地使用。当前项目更偏向单人本地运行，如果要改造成多用户 SaaS 模式，还需要额外做账号隔离、任务队列隔离、存储隔离等改造。

### 1）准备 Python 环境

结合当前整理到的操作记录，创建环境时大概率就是先用 Anaconda 新建一个独立环境 `matrix`，然后进入这个环境再执行后续安装命令。推荐写成下面这样：

```bash
conda create -n matrix python=3.12 -y
conda activate matrix
```

如果你本地之前已经创建过这个环境，那么就**不需要重复执行** `conda create`，直接执行：

```bash
conda activate matrix
```

### 2）安装依赖

以下命令都建议在 `matrix` 项目对应环境中执行：

```bash
pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple
playwright install chromium
```

> 说明：`requirements.txt` 里有些依赖是给小红书等平台准备的，即使你当前只用视频号，也可以一起安装，不影响使用。

### 3）准备 Redis 和 MySQL

项目运行依赖 **Redis** 和 **MySQL**：

- Redis：存储登录二维码、登录状态、部分运行缓存
- MySQL：存储账号信息、发布任务队列等业务数据

实际业务里可以理解为：

- **Redis 存一手临时状态**
- **MySQL 存一手持久业务数据**

请先确保本地 Redis、MySQL 已启动，并在 `conf.py` 中配置好连接信息。

### 4）修改 conf.py

你自己的图片、视频放哪里，取决于 `conf.py` 中的业务路径配置。需要重点确认：

```python
BASE_PATH = 根目录绝对路径（用于文件路径处理）

REDIS_CONF = Redis配置（用于记录登录二维码、登录状态等）

MYSQL_CONF = Mysql配置（用于登录或发送视频数据库队列）
```

### 5）导入数据库

将 `database/matrix.sql` 导入 MySQL。

```bash
mysql -u 用户名 -p 数据库名 < database/matrix.sql
```

导入后，后续登录信息、任务队列等都会写入数据库表中。

### 6）执行视频号登录脚本

视频号登录命令如下：

```bash
python user_queue_login.py 2
```

其中参数说明：

- `1`：抖音
- `2`：视频号
- `3`：小红书
- `4`：快手

执行后，用户需要扫码登录视频号。

### 7）确认账号是否登录成功

扫码成功后，可以去数据库表 `mx_account_info` 中查看是否新增了自己的账号信息。

这里需要特别注意表里的账号主键 ID，因为后面创建发布任务时要用到：

- `account_info_id` = 你自己新登录出来的第三方授权用户 ID

对应表字段注释里也写了：

```sql
account_info_id bigint(20) unsigned NOT NULL DEFAULT '0' COMMENT '第三方授权用户ID'
```

### 8）新增视频号发布任务

登录成功后，就可以往任务表 `mx_publish_task_video_queue` 中插入一条待发布任务。

例如：

```sql
INSERT INTO mx_publish_task_video_queue 
(uid, type, account_info_id, title, tags, preview, path, url, location, publish_date, status, created_at, updated_at) 
VALUES (1, 2, 4, '细腻的玉石', '', '', 'demo.mp4', 'demo.mp4', '重庆市', '', 0, UNIX_TIMESTAMP(), UNIX_TIMESTAMP());
```

字段说明：

- `type=2` 表示视频号
- `account_info_id=4` 这里只是示例，**必须替换成你自己新登录出来的账号 ID**
- `path` / `url` 对应视频路径或业务文件地址，具体要结合你的 `conf.py` 配置来看
- `status=0` 表示待处理

`type` 字段在 SQL 中的定义如下：

```sql
type tinyint(3) unsigned NOT NULL DEFAULT '0' COMMENT '上传类型：1：抖音；2：视频号；3：小红书；4：快手'
```

### 9）执行发布脚本

确认任务已写入数据库后，执行：

```bash
python publish_video_queue.py
```

这个脚本会自动从数据库任务队列中读取待发布任务，并按顺序执行发布。

### 10）补充说明

- 以上命令请都在 **Anaconda 的 `matrix` 环境**中执行
- 这个项目当前更适合**单人本地使用**
- 如果是多用户场景，需要对账号、任务、缓存、文件存储做进一步隔离改造
- 如果发布失败，通常优先排查：
  - `conf.py` 配置是否正确
  - Redis / MySQL 是否正常连接
  - 视频路径是否正确
  - Playwright 浏览器是否安装完成
  - 平台页面结构是否变化（CSS 选择器可能失效）

一、修改conf.py配置文件
```
BASE_PATH = 根目录绝对路径（用于文件路径处理）

REDIS_CONF : Redis配置（用于记录登录二维码，登录状态等）

MYSQL_CONF : Mysql配置（用于登录或发送视频数据库队列）
```

二、导入数据库
主要用于登录和发送数据库队列。

```
将database目录中的matrix.sql导入数据库,具体表结构也不复杂，请参考sql中的注释
```

三、需使用supervisor守护进程完成脚本的管理

1、登陆脚本

```
python3 user_queue_login.py 1 //此字段是登陆类型：1：抖音；2：视频号；3：小红书；4：快手

注：

小红书登录需要开启flask的请求服务，用来获取小红书的x-s和x-t需要将xhs-api目录下的app2024.py服务先启动。

```

2、视频上传脚本

```
python3 publish_video_queue.py 无需参数，不区分平台，按用户发布顺序逐一发布视频

```

3、可自行在代码中修改headless为True或者False，为False的时候可以看到浏览器界面方便调试

<b>注意，如果为False的时候在linux下运行需要安装xvfb-run来运行脚本</b>

<b>注意，本脚本运行需要Mysql和Redis，请先开启</b>

<b>注意，修改代码需要了解css知识，如果代码有问题，一般是css选择器不匹配可以自行修改</b>

四、如何获取数据

```
1、登录二维码可以从redis中直接取值(base64的数据)，具体获取数据方式请查阅代码

2、有时候抖音登录会出现需要发送短信的情况，也已经处理，可以从缓存获取标识来处理

3、登陆的cookie都存在各个平台代码（如抖音：douyin_uploader）目录的account目录(如果没有请先创建)中，请注意需要有目录权限，登陆后用户信息会存储到mx_account_info表中

4、自己可以尝试开启或者关闭headless（是否在运行过程开启浏览器界面）

```

五、基于别人的项目个人的本地运行的使用体验 来源项目:https://github.com/kebenxiaoming/matrix


六、参考项目：
- https://github.com/dreammis/social-auto-upload
- https://github.com/wanghaisheng/tiktoka-studio-uploader
- https://github.com/Superheroff/douyin_uplod
- https://github.com/lishang520/DouYin-Auto-Upload.git
- https://github.com/ReaJason/xhs

---