import requests
from bs4 import BeautifulSoup
from urllib.parse import urljoin, urlparse
import os
import time
from datetime import datetime

import configparser


#下一步进行代码优化

def get_file_time(file_url, timeout=10):
    """
    获取文件的详细信息（大小和最后修改时间）

    参数:
        file_url (str): 文件的URL
        timeout (int): 请求超时时间（秒）

    返回:
        dict: 包含文件大小和最后修改时间的字典
    """
    try:
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
        }

        # 发送HEAD请求获取文件信息（不下载内容）
        response = requests.head(file_url, headers=headers, timeout=timeout, allow_redirects=True)
        response.raise_for_status()

        return response.headers.get('Last-Modified', '未知')

    except Exception as e:
        print(f"获取文件信息失败: {e}")
        return "None"


def download_file(file_url, save_path=None, chunk_size=8192):
    """
    下载文件到指定路径

    参数:
        file_url (str): 文件的URL
        save_path (str): 保存路径，默认为当前目录
        chunk_size (int): 下载块大小

    返回:
        bool: 下载是否成功
    """
    try:
        if save_path is None:
            save_path = os.path.basename(urlparse(file_url).path) or "downloaded_file"

        # 确保保存目录存在
        os.makedirs(os.path.dirname(save_path), exist_ok=True)

        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
        }

        response = requests.get(file_url, headers=headers, stream=True)
        response.raise_for_status()

        total_size = int(response.headers.get('content-length', 0))
        downloaded_size = 0

        with open(save_path, 'wb') as file:
            for chunk in response.iter_content(chunk_size=chunk_size):
                if chunk:
                    file.write(chunk)
                    downloaded_size += len(chunk)

                    # 显示下载进度（如果有文件大小信息）
                    if total_size > 0:
                        percent = (downloaded_size / total_size) * 100
                        print(f"\r下载进度: {percent:.1f}% ({downloaded_size}/{total_size} bytes)", end='')

        print(f"\n文件已下载: {save_path}")
        return True

    except Exception as e:
        print(f"\n下载失败: {e}")
        return False



#简单的实现
def get_file_list(url, timeout=10):
    """
        获取HTTP服务器上的文件和文件夹列表

        参数:
            url (str): 目标网站的URL（可以指向特定目录）
            timeout (int): 请求超时时间（秒）

        返回:
            dict: 包含文件夹和文件信息的字典
        """
    # 确保URL以斜杠结尾（对于目录）
    if not url.endswith('/'):
        url += '/'

    try:
        # 发送HTTP GET请求
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
        }

        response = requests.get(url, headers=headers, timeout=timeout)
        response.raise_for_status()  # 如果请求失败则抛出异常

        # 检查服务器是否返回目录列表（通常是Apache/nginx的目录索引页面）
        if 'index of' in response.text.lower():
            print("检测到目录索引页面")

        # 解析HTML内容
        soup = BeautifulSoup(response.content, 'html.parser')

        # 初始化结果字典
        result = {
            'current_directory': url,
            'folders': [],
            'files': []
        }

        # 查找所有链接
        for link in soup.find_all('a', href=True):
            href = link['href']
            link_text = link.get_text(strip=True)

            # 跳过空链接和当前目录链接
            if not href or href == './' or href.startswith('?'):
                continue

            # 跳过父目录链接（已经处理过）
            if href == '../' or link_text.lower() == 'parent directory':
                continue

            # 构建完整URL
            full_url = urljoin(url, href)

            # 判断是文件夹还是文件
            if href.endswith('/'):
                # 这是一个文件夹
                folder_name = href.rstrip('/')
                if '/' in folder_name:
                    folder_name = folder_name.split('/')[-1]

                result['folders'].append({
                    'name': folder_name,
                    'url': full_url,
                    'link_text': link_text
                })
            else:
                # 这是一个文件
                file_name = href
                if '/' in file_name:
                    file_name = file_name.split('/')[-1]

                file_time = response.headers.get('Last modified', "None")

                if file_time == "None":
                    file_time = get_file_time(full_url)

                result['files'].append({
                    'name': file_name,
                    'url': full_url,
                    'link_text': link_text,
                    'time': file_time
                })

        return result

    except requests.exceptions.RequestException as e:
        print(f"请求错误: {e}")
        return None
    except Exception as e:
        print(f"发生错误: {e}")
        return None


def get_file_time_from_url(url):
    """
    从URL获取文件的创建/修改时间

    参数:
        url (str): 文件URL

    返回:
        datetime: 文件时间，如果无法获取则返回None
    """
    try:
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
        }

        # 发送HEAD请求获取文件信息（不下载内容）
        response = requests.head(url, headers=headers, timeout=10, allow_redirects=True)
        response.raise_for_status()

        # 尝试从响应头获取最后修改时间
        last_modified = response.headers.get('Last-Modified')
        if last_modified:
            # 解析HTTP日期格式 (例如: "Wed, 21 Oct 2015 07:28:00 GMT")
            return datetime.strptime(last_modified, '%a, %d %b %Y %H:%M:%S %Z')

        # 如果没有最后修改时间，尝试获取其他时间信息
        date_header = response.headers.get('Date')
        if date_header:
            return datetime.strptime(date_header, '%a, %d %b %Y %H:%M:%S %Z')

        return None

    except Exception as e:
        print(f"获取文件时间失败 {url}: {e}")
        return None


def parse_http_date(date_string):
    """
    解析HTTP日期时间字符串为datetime对象

    参数:
        date_string (str): HTTP日期时间字符串，如 "Tue, 11 Nov 2025 18:28:25 GMT"

    返回:
        datetime: 解析后的datetime对象
    """
    # 定义HTTP日期时间格式
    http_date_formats = [
        '%a, %d %b %Y %H:%M:%S GMT',  # RFC 1123格式
        '%A, %d-%b-%y %H:%M:%S GMT',  # RFC 850格式
        '%a %b %d %H:%M:%S %Y'  # asctime格式
    ]

    for fmt in http_date_formats:
        try:
            return datetime.strptime(date_string, fmt)
        except ValueError:
            continue

    # 如果所有格式都失败，尝试更灵活的方法
    try:
        # 移除星期几信息，尝试解析剩余部分
        parts = date_string.split(' ', 1)
        if len(parts) > 1:
            return datetime.strptime(parts[1], '%d %b %Y %H:%M:%S GMT')
    except ValueError:
        pass

    # 如果仍然无法解析，返回当前时间
    print(f"警告: 无法解析时间字符串 '{date_string}'，使用当前时间代替")
    return datetime.now()

def download_with_filter(file_dict, filter_dict, save_path = 'Z:/GIT'):

    os.makedirs(save_path, exist_ok=True)
    downloaded_count = 0
    skipped_count = 0

    # 遍历文件字典

    for file_info in file_dict:
        # 检查文件时间是否符合过滤条件
        if file_info.get("time") is None:
            print(f"  跳过 {file_info['name']}: 无时间信息")
            skipped_count += 1
            continue

        file_time = parse_http_date(file_info.get("time"))

        # 应用时间过滤条件
        if "MaxTime" in filter_dict and file_time > filter_dict["MaxTime"]:
            print(f"  跳过 {file_info['name']}: 文件时间 {file_time} 晚于最大时间 {filter_dict['MaxTime']}")
            skipped_count += 1
            continue

        if "MinTime" in filter_dict and file_time < filter_dict["MinTime"]:
            print(f"  跳过 {file_info['name']}: 文件时间 {file_time} 早于最小时间 {filter_dict['MinTime']}")
            skipped_count += 1
            continue

        # 下载文件
        print(f"  下载 {file_info['name']} (时间: {file_time})")
        if download_single_file(file_info["url"], save_path, file_info['name']):
            downloaded_count += 1
        else:
            skipped_count += 1

    print(f"\n下载完成! 成功: {downloaded_count}, 跳过: {skipped_count}")
    return downloaded_count



def download_single_file(url, save_path, filename):
    """
    下载单个文件

    参数:
        url (str): 文件URL
        save_path (str): 保存路径
        filename (str): 文件名（用于显示）

    返回:
        bool: 下载是否成功
    """
    try:
        # 设置请求头
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
        }

        # 发送请求
        response = requests.get(url, headers=headers, stream=True, timeout=30)
        response.raise_for_status()

        # 获取文件大小（用于显示进度）
        total_size = int(response.headers.get('content-length', 0))
        downloaded_size = 0

        file_save_path = os.path.join(save_path, filename)
        # 下载文件
        with open(file_save_path, 'wb') as file:
            for chunk in response.iter_content(chunk_size=8192):
                if chunk:
                    file.write(chunk)
                    downloaded_size += len(chunk)

                    # 显示下载进度（如果有文件大小信息）
                    if total_size > 0:
                        percent = (downloaded_size / total_size) * 100
                        print(f"\r下载 {filename}: {percent:.1f}%", end='')

        print(f"\r下载 {filename}: 完成{' ' * 20}")  # 清除进度条
        return True

    except requests.exceptions.RequestException as e:
        print(f"\r下载 {filename}: 失败 - {e}")
        return False
    except Exception as e:
        print(f"\r下载 {filename}: 失败 - {e}")
        return False






# 使用示例
if __name__ == "__main__":

    #获取文件列表
    #应该是这样的 url -> 获取信息 包括文件列表 ->

    file_path = "Z:/GCMP/gcmp-main/gcmp-main/configfile/pod.ini"
    config = configparser.ConfigParser()
    config.read(file_path)

    # 替换为你要浏览的网站URL
    # target_url = "https://gstreamer.freedesktop.org/data/pkg/android/1.26.8/"  # 示例URL，需要替换为实际URL
    target_url = "https://gstreamer.freedesktop.org/data/pkg/android/1.0.10/"
    # target_url = "https://download.qt.io/archive/qt/5.15/"

    # 获取目录列表
    print(f"正在获取 {target_url} 的目录列表...")
    directory_listing = get_file_list(target_url)

    if directory_listing:
        # 显示文件夹列表
        if directory_listing['folders']:
            print(f"\n找到 {len(directory_listing['folders'])} 个文件夹:")
            for i, folder in enumerate(directory_listing['folders'], 1):
                print(f"{i}. {folder['name']} -> {folder['url']}")

        if directory_listing['files']:
            print(f"\n找到 {len(directory_listing['files'])} 个文件:")

            filter_dict = {
                "MinTime": datetime(2013, 8, 29, 15, 15, 0),
                "MaxTime": datetime(2013, 8, 29, 15, 20, 0)
            }

            if config.has_section('ViewLink'):
               download_with_filter(directory_listing['files'], filter_dict)  #config.get('ViewLink', 'DOWNLOAD_DIR')

    else:
        print("无法获取目录列表。可能的原因：")
        print("1. 服务器不支持目录浏览")
        print("2. 需要认证")
        print("3. URL不正确")
        print("4. 网络连接问题")




    # if directory_listing:
    #     print(f"\n当前目录: {directory_listing['current_directory']}")
    #
    #     if directory_listing['parent_directory']:
    #         print(f"父目录: {directory_listing['parent_directory']}")
    #
    #     # 显示文件夹列表
    #     if directory_listing['folders']:
    #         print(f"\n找到 {len(directory_listing['folders'])} 个文件夹:")
    #         for i, folder in enumerate(directory_listing['folders'], 1):
    #             print(f"{i}. {folder['name']} -> {folder['url']}")
    #
    #     # 显示文件列表
    #     if directory_listing['files']:
    #         print(f"\n找到 {len(directory_listing['files'])} 个文件:")
    #         for i, file_info in enumerate(directory_listing['files'], 1):
    #             # 获取更详细的文件信息
    #             detailed_info = get_file_info(file_info['url'])
    #
    #             print(f"{i}. {file_info['name']}")
    #             print(f"   大小: {file_info.get('size', '未知')} | 服务器信息: {detailed_info['size']}")
    #             print(
    #                 f"   修改时间: {file_info.get('last_modified', '未知')} | 服务器信息: {detailed_info['last_modified']}")
    #             print(f"   类型: {detailed_info['content_type']}")
    #             print(f"   链接: {file_info['url']}")
    #             print()
    #
    #     # 询问用户是否要递归浏览目录结构
    #     choice = input("是否要递归浏览目录结构？(y/n): ").lower()
    #     if choice == 'y':
    #         max_depth = int(input("请输入最大递归深度 (默认3): ") or "3")
    #         print("\n开始递归浏览目录结构...")
    #         full_structure = browse_http_server(target_url, max_depth=max_depth)
    #
    #         # 这里可以添加代码来显示或保存完整的目录结构
    #
    #     # 询问用户是否要下载文件
    #     choice = input("是否要下载文件？(y/n): ").lower()
    #     if choice == 'y' and directory_listing['files']:
    #         # 创建下载目录
    #         download_dir = "downloaded_files"
    #         os.makedirs(download_dir, exist_ok=True)
    #
    #         # 让用户选择要下载的文件
    #         file_indices = input("请输入要下载的文件编号（多个文件用逗号分隔，或输入'all'下载全部）: ")
    #
    #         if file_indices.lower() == 'all':
    #             files_to_download = directory_listing['files']
    #         else:
    #             indices = [int(i.strip()) for i in file_indices.split(',') if i.strip().isdigit()]
    #             files_to_download = [directory_listing['files'][i - 1] for i in indices if
    #                                  1 <= i <= len(directory_listing['files'])]
    #
    #         for file_info in files_to_download:
    #             filename = file_info['name']
    #             save_path = os.path.join(download_dir, filename)
    #             print(f"正在下载: {filename}")
    #             download_file(file_info['url'], save_path)
    #             time.sleep(1)  # 添加延迟避免请求过于频繁
    # else:
    #     print("无法获取目录列表。可能的原因：")
    #     print("1. 服务器不支持目录浏览")
    #     print("2. 需要认证")
    #     print("3. URL不正确")
    #     print("4. 网络连接问题")


