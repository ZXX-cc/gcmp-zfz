from ftplib import FTP
import os


def ftp_connect(host, username, password):
    """连接 FTP 服务器"""
    ftp = FTP(host)
    ftp.login(username, password)
    print("连接成功")
    return ftp


def get_file_and_dir_list(ftp):
    """获取当前目录下的文件和文件夹列表"""
    files = []
    dirs = []
    for item in ftp.nlst():
        try:
            ftp.cwd(item)
            dirs.append(item)
            ftp.cwd("..")
        except:
            files.append(item)
    return files, dirs


def download_files(ftp, remote_dir, local_dir):
    """下载远程目录下的所有文件到本地目录"""
    if not os.path.exists(local_dir):
        os.makedirs(local_dir)

    ftp.cwd(remote_dir)
    files, _ = get_file_and_dir_list(ftp)

    for file in files:
        local_path = os.path.join(local_dir, file)
        with open(local_path, "wb") as f:
            ftp.retrbinary(f"RETR {file}", f.write)
        print(f"下载完成：{file}")



def download_file_via_ftp(host, username, password, remote_path, local_path, port=21):
    """
    通过FTP下载文件

    Args:
        host: FTP服务器地址
        username: 用户名
        password: 密码
        remote_path: 远程文件路径
        local_path: 本地保存路径
        port: FTP端口，默认21
    """
    ftp = None
    try:
        # 1. 连接到FTP服务器
        ftp = FTP()
        ftp.connect(host, port)
        print(f"已连接到FTP服务器: {host}")

        # 2. 登录
        ftp.login(username, password)
        print("登录成功")

        # 3. 设置传输模式（二进制模式）
        ftp.voidcmd("TYPE I")

        # 4. 确保本地目录存在
        local_dir = os.path.dirname(local_path)
        if local_dir and not os.path.exists(local_dir):
            os.makedirs(local_dir)

        # 5. 下载文件
        with open(local_path, 'wb') as local_file:
            ftp.retrbinary(f'RETR {remote_path}', local_file.write)

        print(f"文件下载成功: {local_path}")
        return True

    except Exception as e:
        print(f"下载失败: {e}")
        return False

    finally:
        # 6. 关闭连接
        if ftp:
            ftp.quit()
            print("FTP连接已关闭")


def list_ftp_directory(host, username, password, remote_dir="/", port=21):
    """列出FTP目录内容"""
    ftp = None
    try:
        ftp = FTP()
        ftp.connect(host, port)
        ftp.login(username, password)

        # 切换到指定目录
        ftp.cwd(remote_dir)

        # 列出文件和目录
        files = []
        ftp.dir(files.append)

        print(f"目录 {remote_dir} 的内容:")
        for file_info in files:
            print(file_info)

        return files

    except Exception as e:
        print(f"列出目录失败: {e}")
        return []

    finally:
        if ftp:
            ftp.quit()


def download_directory(host, username, password, remote_dir, local_dir, port=21):
    """下载整个目录"""
    ftp = None
    try:
        ftp = FTP()
        ftp.connect(host, port)
        ftp.login(username, password)
        ftp.cwd(remote_dir)

        # 创建本地目录
        if not os.path.exists(local_dir):
            os.makedirs(local_dir)

        # 获取文件列表
        file_list = ftp.nlst()

        for filename in file_list:
            remote_file = f"{remote_dir}/{filename}"
            local_file = os.path.join(local_dir, filename)

            # 跳过目录（简单处理，实际应该递归处理）
            if filename not in ['.', '..']:
                try:
                    with open(local_file, 'wb') as f:
                        ftp.retrbinary(f'RETR {filename}', f.write)
                    print(f"下载成功: {filename}")
                except Exception as e:
                    print(f"下载 {filename} 失败: {e}")

        return True

    except Exception as e:
        print(f"下载目录失败: {e}")
        return False

    finally:
        if ftp:
            ftp.quit()




def explore_ftp_directory(host, username="anonymous", password="user@example.com"):
    """
    交互式浏览FTP目录
    """
    ftp = None
    try:
        ftp = FTP()
        ftp.connect(host, timeout=10)
        ftp.login(username, password)

        current_dir = "/"
        ftp.cwd(current_dir)

        while True:
            print(f"\n当前目录: {ftp.pwd()}")
            print("输入 'ls' 查看当前目录")
            print("输入 'cd 目录名' 进入子目录")
            print("输入 'cd /' 返回根目录")
            print("输入 'up' 返回上级目录")
            print("输入 'quit' 退出")

            command = input("\n请输入命令: ").strip().split()

            if not command:
                continue

            if command[0] == "quit":
                break

            elif command[0] == "ls":
                files = []
                ftp.dir(files.append)
                print(f"\n目录内容 ({len(files)} 个条目):")
                print("-" * 50)
                for i, file_info in enumerate(files):
                    print(f"{i + 1:2d}. {file_info}")

            elif command[0] == "cd" and len(command) > 1:
                try:
                    if command[1] == "/":
                        ftp.cwd("/")
                    else:
                        ftp.cwd(command[1])
                except Exception as e:
                    print(f"无法切换到目录: {e}")

            elif command[0] == "up":
                try:
                    # 返回上级目录
                    ftp.cwd("..")
                except Exception as e:
                    print(f"无法返回上级目录: {e}")

            else:
                print("未知命令")

    except Exception as e:
        print(f"错误: {e}")

    finally:
        if ftp:
            ftp.quit()


def main():

#FTP下载数据流程  读取ftp host port等信息-> 连接 -> 进入到文件夹内部-> 输出文件列表-> 设置下载路径等信息->下载到指定位置

    host = "ftp.freebsd.org"
    port = 21
    username = "anonymous"
    password = "anonymous"
    remote_dir = "/"
    local_dir = "Z:/GCMP/test"

    # 其他可用的FTP测试服务器
    test_servers = [
        {
            'host': 'ftp.swfwmd.state.fl.us',
            'username': 'anonymous',
            'password': 'anonymous'
        },
        {
            'host': 'ftp.freebsd.org',
            'username': 'anonymous',
            'password': 'anonymous'
        }
    ]


    try:
        # 连接 FTP
        ftp = FTP()
        ftp.connect(host, port)
        ftp.login(username, password)
        print(f"成功连接到 {host}:{port}")

        directories_to_try = ['/', '/pub', '/incoming', '/upload']
        for dir_path in directories_to_try:
            try:
                ftp.cwd(dir_path)
                current_dir = ftp.pwd()
                print(f"当前目录：{current_dir}")

                # 列出文件
                files = ftp.nlst()
                print(f"文件列表：{files}")

                # 详细列表
                ftp.retrlines('LIST')

            except Exception as e:
                print(f"目录 {dir_path} 访问失败: {e}")

        # 进入远程目录
        ftp.cwd(remote_dir)
        print(f"当前目录：{ftp.pwd()}")

        # 获取文件列表
        files, dirs = get_file_and_dir_list(ftp)
        print(f"文件列表：{files}")
        print(f"文件夹列表：{dirs}")

        # 下载文件
        download_files(ftp, remote_dir, local_dir)


    except Exception as e:
        print(f"错误：{e}")
    finally:
        # 断开连接
        ftp.quit()
        print("连接已断开")




if __name__ == "__main__":
    main()

