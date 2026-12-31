# 环境搭建与运行

这份文档教你在自己的 **Windows** 电脑上，从 GitHub 把系统的代码拉下来，一步一步装好需要的东西，直到能在浏览器里打开使用。**不需要任何编程基础。**

照着做大约需要 1 小时，其中大部分时间是下载和安装软件。

本文档里输入到命令提示符和 MySQL 里的命令，都在 Windows 上从一台干净的电脑环境（新建的 Python 环境、新拉取的代码、空白的数据库）实际执行过。四个软件的安装是图形界面的安装向导，按向导的默认选项一路点下去即可，文中标出了需要留意的几处。

## 0. 先读这里

### 最后你会得到什么

一个运行在你自己电脑上的网站：后端、前端、数据库三个程序在你电脑上运行，用浏览器打开 `http://localhost:5173` 就能使用。

### 需要准备什么

- 一台 Windows 10 或 Windows 11 电脑，能上网。
- 这台电脑的管理员权限（安装软件时要用）。

### 系统由三个程序组成

| 程序 | 是什么 | 用什么软件来运行 |
|---|---|---|
| 数据库 | 存放所有数据（赛事、报名、成绩……） | MySQL |
| 后端 | 处理业务逻辑，向前端提供数据 | Python |
| 前端 | 你在浏览器里看到的页面 | Node.js |

它们的关系是：**浏览器 ↔ 前端 ↔ 后端 ↔ 数据库**。所以三个都要装、都要运行。

### 一共分四步

1. 安装四个软件：Git、Python、Node.js、MySQL（第 2 到 5 节）。
2. 拉取代码，准备好数据库（第 6、7 节）。
3. 让后端跑起来（第 8 到 12 节）。
4. 让前端跑起来，打开浏览器（第 13、14 节）。

装好以后，以后每次使用只需要做第 15 节里的三步。

## 1. 先学会用「命令提示符」

后面的很多步骤要在「命令提示符」里输入命令。它是一个黑色（或蓝色）的窗口，你输入一行字，按回车，电脑就执行。

### 怎么打开

1. 按键盘上的 `Win + R`（`Win` 是左下角那个 Windows 徽标键）。
2. 输入 `cmd`，按回车。

会打开一个窗口，里面有这样一行，后面是一闪一闪的光标：

```
C:\Users\你的用户名>
```

光标前面的 `C:\Users\你的用户名>` 表示「当前所在的文件夹」。

### 三件要知道的事

1. **输入命令后要按回车**，命令才会执行。
2. **切换到别的文件夹**用 `cd` 命令，比如 `cd /d D:\sports_event_ms`，意思是「进入 D 盘的 sports_event_ms 文件夹」。切换后，那行字会变成 `D:\sports_event_ms>`，说明你已经在这个文件夹里了。
3. **每次新打开一个命令提示符窗口，都从「你的用户名文件夹」开始**。所以后面凡是新开窗口，都要先用 `cd` 进入项目文件夹。本文档每次都会提醒你。

小技巧：在命令提示符窗口里点一下**鼠标右键**，可以把复制的内容粘贴进去。

### 路径里不要有中文和空格

建议把代码放在像 `D:\sports_event_ms` 这样的位置。**不要**放在带中文或空格的路径里（比如 `D:\我的 项目\`），有些工具遇到中文和空格会出问题。

## 2. 安装 Git

Git 是用来从 GitHub 下载代码的工具。

1. 打开 <https://git-scm.com/download/win>，下载后会自动开始安装包的下载。
2. 双击安装包。安装过程中会弹出很多页设置，**全部保持默认，一路点「Next」**，最后点「Install」。
3. 安装完成后，打开命令提示符，输入：

   ```bat
   git --version
   ```

   如果显示类似 `git version 2.x.x`，说明安装成功。

## 3. 安装 Python

Python 是运行后端程序的语言。

1. 打开 <https://www.python.org/downloads/>，下载 **Python 3.12** 的 Windows 安装包（在页面下方找以 `Windows installer (64-bit)` 结尾的 3.12 版本）。
2. 双击安装包。**第一个界面最重要**：先勾选下方的 **「Add python.exe to PATH」**，再点「Install Now」。

   注意：这个勾选的作用是让电脑在任何地方都能找到 Python。漏了勾选，后面的命令会提示找不到 `python`。

3. 安装完成后，**重新打开**一个命令提示符窗口，输入：

   ```bat
   python --version
   ```

   如果显示 `Python 3.12.x`，说明安装成功。

## 4. 安装 Node.js

Node.js 是运行前端程序的平台，它自带一个叫 `npm` 的工具，用来下载前端需要的包。

1. 打开 <https://nodejs.org/>，下载 **LTS 版本**（24 或 22 都可以）。
2. 双击安装包，一路点「Next」，保持默认设置。
3. 安装完成后，**重新打开**一个命令提示符窗口，输入：

   ```bat
   node --version
   npm --version
   ```

   如果显示两个版本号，说明安装成功。

## 5. 安装 MySQL

MySQL 是数据库，用来存放数据。

### 安装

1. 打开 <https://dev.mysql.com/downloads/installer/>，下载 **MySQL Installer**（选较小的那个联网安装包即可）。
2. 双击运行。选择安装类型时选 **「Server only」**（只装服务器），然后点「Execute」，等待下载安装完成。
3. 接下来进入配置向导，大部分保持默认，注意这三处：
   - **Type and Networking**：端口保持默认的 **3306**。
   - **Accounts and Roles**：给 **root** 用户设置一个密码。**一定要记住这个密码**，下面马上要用。
   - **Windows Service**：保持默认。这样 MySQL 会随 Windows 自动启动，不用你每次手动开。
4. 一路点「Next」，最后点「Execute」应用配置，然后「Finish」。

### 验证

在开始菜单里找到 **「MySQL 8.0 Command Line Client」**，打开它。它会让你输入密码，输入刚才给 root 设的密码，回车。看到 `mysql>` 提示符后，输入：

```sql
SELECT VERSION();
```

如果显示 `8.0.x`，说明安装成功。输入 `exit` 回车退出。

## 6. 拉取代码

1. 打开命令提示符。
2. 进入你想放代码的位置。下面以 D 盘根目录为例：

   ```bat
   cd /d D:\
   ```

3. 拉取代码：

   ```bat
   git clone https://github.com/cgsjbhj/sports_event_ms.git
   ```

   等几秒到几分钟，取决于网速。完成后 D 盘会多出一个 `sports_event_ms` 文件夹。

4. 进入这个文件夹：

   ```bat
   cd sports_event_ms
   ```

   此时提示符变成 `D:\sports_event_ms>`。输入 `dir` 回车，能看到 `apps`、`frontend`、`manage.py`、`requirements.txt` 等文件和文件夹，说明代码完整。

## 7. 准备数据库

代码拉下来后，数据库里还是空的。这一步是给系统建一个专门的库和一个账号。

1. 打开 **「MySQL 8.0 Command Line Client」**，输入 root 密码。
2. 把下面几行复制，粘贴进去（在窗口里点鼠标右键），按回车。

   先把 `这里换成你的密码` 改成你自己定的一个密码：**至少 8 位，只用字母和数字，不要有空格和符号**。

   ```sql
   CREATE DATABASE sports_event_ms CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;
   CREATE USER 'sports_event_ms'@'localhost' IDENTIFIED BY '这里换成你的密码';
   CREATE USER 'sports_event_ms'@'127.0.0.1' IDENTIFIED BY '这里换成你的密码';
   GRANT ALL PRIVILEGES ON sports_event_ms.* TO 'sports_event_ms'@'localhost';
   GRANT ALL PRIVILEGES ON sports_event_ms.* TO 'sports_event_ms'@'127.0.0.1';
   FLUSH PRIVILEGES;
   ```

   每一行都要以分号 `;` 结尾，然后按回车。每执行成功一行，都会显示 `Query OK`。

3. 核对一下。输入：

   ```sql
   SHOW DATABASES;
   ```

   列表里应该有 `sports_event_ms`。输入 `exit` 回车退出。

几点说明：

- 第一行建了一个叫 `sports_event_ms` 的库，系统所有的表都放在里面。
- `utf8mb4` 是一种字符编码，能正确保存中文。
- 建了两个账号，是因为不同电脑上 MySQL 对「本机」的叫法可能不同（有的叫 `localhost`，有的叫 `127.0.0.1`），两个都建就一定能连上。
- 这个账号只能访问 `sports_event_ms` 这一个库，碰不到 MySQL 里的其他数据。
- **请记下你设的密码**，下一步要用。

## 8. 告诉后端怎么连数据库

后端通过项目文件夹里一个叫 `.env` 的文件读取数据库的连接信息。这个文件里写着密码，所以**不在 GitHub 上**，需要你自己建。

1. 打开命令提示符，进入项目文件夹：

   ```bat
   cd /d D:\sports_event_ms
   ```

2. 把项目自带的模板 `.env.example` 复制一份，取名为 `.env`：

   ```bat
   copy .env.example .env
   ```

   提示「已复制 1 个文件」即可。在命令提示符里复制的好处是，文件名一定是 `.env`，不会变成 `.env.txt`。

3. 用记事本打开它：

   ```bat
   notepad .env
   ```

4. 把文件改成下面这样。只需要改带「←」注释的几行，**改完把「←」和后面的注释删掉**，等号两边不要加空格，值不要加引号：

   ```ini
   DJANGO_DEBUG=true
   DJANGO_SECRET_KEY=
   DJANGO_ALLOWED_HOSTS=

   DB_NAME=sports_event_ms
   DB_USER=sports_event_ms
   DB_PASSWORD=这里填第 7 步你设的密码
   DB_HOST=127.0.0.1
   DB_PORT=3306
   ```

   - `DJANGO_DEBUG=true`：在本机开发时用 `true`。
   - `DJANGO_SECRET_KEY` 和 `DJANGO_ALLOWED_HOSTS`：本机使用时留空就行。
   - `DB_NAME`、`DB_USER`：第 7 步建的库和账号。
   - `DB_PASSWORD`：第 7 步你设的密码。
   - `DB_HOST`、`DB_PORT`：数据库在哪台机器、哪个端口。本机就是 `127.0.0.1` 和 `3306`。

5. 保存（按 `Ctrl + S`），关闭记事本。

## 9. 安装后端依赖

后端用到了很多别人写好的 Python 工具包，要把它们装进来。

1. 打开命令提示符，进入项目文件夹：

   ```bat
   cd /d D:\sports_event_ms
   ```

2. 建一个「虚拟环境」。它相当于项目专属的一个小空间，后端需要的工具包都装在里面，不会弄乱电脑上的其他东西：

   ```bat
   python -m venv .venv
   ```

   等十几秒，没有报错就建好了（项目文件夹里会多出一个 `.venv` 文件夹）。**这一步整个安装过程只做一次。**

3. 激活这个虚拟环境：

   ```bat
   .venv\Scripts\activate
   ```

   激活成功后，提示符前面会多出 `(.venv)` 几个字，像这样：`(.venv) D:\sports_event_ms>`。

4. 安装工具包。下面这条命令最后带了 `-i` 和一个网址，是国内的下载源，比默认的快很多：

   ```bat
   python -m pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple
   ```

   会刷出很多行，最后一行是 `Successfully installed Django-5.2.20 ...`。

5. 验证。输入：

   ```bat
   python -c "import django; print(django.get_version())"
   ```

   显示 `5.2.20` 就说明装好了。

## 10. 在数据库里建表

数据库里现在只有一个空的库，这一步把系统需要的表建出来。

确认命令提示符里提示符前面有 `(.venv)`，并且位于 `D:\sports_event_ms`（如果没有，回到第 9 节的第 1、3 步）。依次输入：

```bat
set PYTHONUTF8=1
python manage.py check
python manage.py migrate
```

- `set PYTHONUTF8=1`：让 Python 用统一的编码处理中文，避免乱码。
- `check`：自检。显示 `System check identified no issues (0 silenced).` 说明一切正常。
- `migrate`：建表。会刷出很多行 `Applying ... OK`，最后一行是 `OK`。

## 11. 建第一个管理员账号

系统里现在一个账号都没有。先建一个管理员账号，才能登录进去创建其他账号：

```bat
python manage.py create_admin --username admin
```

它会提示「管理员密码：」。输入密码（**输入时屏幕上不显示任何字符，这是正常的**），按回车。看到「已创建管理员账号 admin」就成功了。

密码要求：至少 8 位，同时包含字母和数字。**记住这个密码。**

## 12. 启动后端

```bat
python manage.py runserver
```

看到类似下面的两行，说明后端启动成功：

```
Starting development server at http://127.0.0.1:8000/
Quit the server with CTRL-BREAK.
```

**这个命令提示符窗口不要关**，关了后端就停了。把它最小化。

验证一下：打开浏览器，访问 `http://127.0.0.1:8000/api/v1/health/ready`（注意最后有 `/ready`。这个地址除了检查后端，还会试着连一次数据库）。看到下面这样的内容，说明后端已经正常工作，并且连上了数据库：

```json
{"code": 0, "message": "\u6210\u529f", "data": {"status": "ok"}}
```

其中 `\u6210\u529f` 就是「成功」两个字。汉字在这种内容里会显示成这种样子，是正常的。

如果显示的内容里有 `"code": 503`，说明后端已经启动，但没有连上数据库，按第 17 节里两条数据库相关的办法处理。

## 13. 安装并启动前端

前端需要**另开一个**命令提示符窗口，因为第 12 节那个窗口正在运行后端，不能动。

1. 按 `Win + R`，输入 `cmd`，回车，打开一个新窗口。
2. 进入前端的文件夹：

   ```bat
   cd /d D:\sports_event_ms\frontend
   ```

3. （可选，但推荐）把 npm 的下载源换成国内的镜像，下载会快很多：

   ```bat
   npm config set registry https://registry.npmmirror.com
   ```

4. 安装前端需要的包。**这一步整个安装过程只做一次。**

   ```bat
   npm install
   ```

   会刷出很多行，等它结束。中间出现几行 `warn` 不用管，只要没有红色的 `ERR` 就可以。

5. 启动前端：

   ```bat
   npm run dev
   ```

   看到类似下面的内容，说明启动成功：

   ```
     ➜  Local:   http://localhost:5173/
   ```

   **这个窗口也不要关。**

## 14. 打开系统

打开浏览器，访问：

```
http://localhost:5173
```

看到登录页就成功了。用第 11 步建的管理员账号登录（用户名 `admin`，密码是你设的那个），会进入蓝色的后台。

**注意地址里要用 `localhost`，不要用 `127.0.0.1`。**

接下来怎么用，见[使用教程](user_guide.md)。

## 15. 以后每次使用

软件装好以后，以后每次使用系统只需要三步。每次都是先打开两个命令提示符窗口。

**第一步：启动后端。** 打开命令提示符，依次输入：

```bat
cd /d D:\sports_event_ms
.venv\Scripts\activate
set PYTHONUTF8=1
python manage.py runserver
```

**第二步：启动前端。** 再打开一个命令提示符窗口，依次输入：

```bat
cd /d D:\sports_event_ms\frontend
npm run dev
```

**第三步：打开浏览器**，访问 `http://localhost:5173`。

用完了，在两个窗口里各按一次 `Ctrl + C`，程序就停了。

MySQL 不用你管，它随 Windows 自动启动。`.venv` 虚拟环境已经建好，也不用重建，只需要「激活」（就是 `.venv\Scripts\activate` 那一行）。

## 16. 更新到最新的代码

系统以后可能会更新。把代码更新到最新版本，按下面的步骤做：

1. 如果后端和前端正在运行，先在两个窗口里按 `Ctrl + C` 停掉。
2. 打开命令提示符：

   ```bat
   cd /d D:\sports_event_ms
   git pull
   ```

   `git pull` 会把最新的代码拉下来。

3. 更新后端可能新增的工具包和数据库表：

   ```bat
   .venv\Scripts\activate
   set PYTHONUTF8=1
   python -m pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple
   python manage.py migrate
   ```

4. 更新前端可能新增的包：

   ```bat
   cd frontend
   npm install
   ```

5. 回到[第 15 节](#15-以后每次使用)，照常启动。

## 17. 常见问题

### 输入 `python` 后提示「'python' 不是内部或外部命令」，或者弹出了微软应用商店

安装 Python 时没有勾选「Add python.exe to PATH」。最简单的办法是重新运行 Python 安装包，选择「Modify」或卸载后重装，记得勾选这一项。装完**重新打开**命令提示符窗口再试。

### 输入 `git` 或 `npm` 提示「不是内部或外部命令」

一般是装完软件后没有重新打开命令提示符窗口。**关掉当前窗口，重新打开一个**再输入。

### `.venv\Scripts\activate` 报错，提示「禁止运行脚本」

你用的是 PowerShell，不是命令提示符。按 `Win + R` 输入 `cmd` 回车，改用命令提示符。如果一定要用 PowerShell，先在 PowerShell 里输入 `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` 回车，再输 `Y` 回车，然后就可以激活了。

### 安装后端工具包很慢，或者报超时错误

确认命令后面带了 `-i https://pypi.tuna.tsinghua.edu.cn/simple`。网络不稳定时，等一会儿再重新执行同一条命令，已经装好的不会重复装。

### 提示 `Access denied for user 'sports_event_ms'@'localhost'`（使用密码：是）

数据库密码不对。检查两处：第 7 节建账号时设的密码，和 `.env` 文件里 `DB_PASSWORD=` 后面的密码，两处必须一模一样。改了 `.env` 要保存，并把后端停下来（`Ctrl + C`）再重新启动。

### 提示 `Can't connect to MySQL server on '127.0.0.1'`，后面跟着 `(10061)`

MySQL 没有在运行。按 `Win + R`，输入 `services.msc` 回车，在列表里找到名字以 `MySQL` 开头的服务，右键点「启动」。再检查 `.env` 里 `DB_PORT` 是不是 `3306`。

### 提示 `Unknown database 'sports_event_ms'`

还没有建库。回到第 7 节，把那几条语句执行一遍。

### 命令提示符里中文显示成乱码

输入 `set PYTHONUTF8=1` 回车，再输入 `chcp 65001` 回车，然后重新执行刚才的命令。

### 浏览器打不开页面

- 确认地址是 `http://localhost:5173`，用的是 `localhost`。
- 确认两个命令提示符窗口都开着，里面没有红色的报错。
- 确认两个窗口里都启动了（一个显示 `Starting development server`，一个显示 `Local: http://localhost:5173/`）。

### 页面能打开，但提示「网络连接失败」或数据出不来

后端没在运行，或者启动后端时报了错。看运行后端的那个窗口：如果有报错，多半是连不上数据库，按上面两条数据库相关的办法处理。

### `.env` 文件找不到，或者变成了 `.env.txt`

用记事本「另存为」时容易多出一个 `.txt`。删掉错的文件，回到第 8 节用 `copy .env.example .env` 命令重新复制。

### 提示某个端口被占用（`10048` 或 `EADDRINUSE`）

说明之前启动的程序还没停。在运行程序的窗口里按 `Ctrl + C` 停掉；找不到那个窗口的话，重启电脑再按第 15 节启动。

## 18. 想让别人也能访问

上面搭好的系统只能在你自己的电脑上用（`localhost` 的意思就是「本机」）。如果想让别人通过网络访问，需要把系统**部署**到服务器上。那是进阶内容，做法写在仓库的 `k8s/README.md` 里，需要一些服务器和 Linux 的知识。

## 附：全部命令速查

装好四个软件之后，从零到运行，按顺序就是下面这些命令。

```bat
:: 拉取代码
cd /d D:\
git clone https://github.com/cgsjbhj/sports_event_ms.git
cd sports_event_ms

:: 配置文件
copy .env.example .env
notepad .env

:: 后端
python -m venv .venv
.venv\Scripts\activate
python -m pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple
set PYTHONUTF8=1
python manage.py migrate
python manage.py create_admin --username admin
python manage.py runserver
```

```sql
-- 在 MySQL 8.0 Command Line Client 里执行（密码换成你自己的）
CREATE DATABASE sports_event_ms CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;
CREATE USER 'sports_event_ms'@'localhost' IDENTIFIED BY '这里换成你的密码';
CREATE USER 'sports_event_ms'@'127.0.0.1' IDENTIFIED BY '这里换成你的密码';
GRANT ALL PRIVILEGES ON sports_event_ms.* TO 'sports_event_ms'@'localhost';
GRANT ALL PRIVILEGES ON sports_event_ms.* TO 'sports_event_ms'@'127.0.0.1';
FLUSH PRIVILEGES;
```

```bat
:: 前端（另开一个命令提示符窗口）
cd /d D:\sports_event_ms\frontend
npm install
npm run dev
```

最后在浏览器打开 `http://localhost:5173`。
