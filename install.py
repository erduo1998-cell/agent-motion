"""Install one Agent Motion workspace. Python 3.10+, standard library only."""
import argparse
import hashlib
import io
from pathlib import Path, PurePosixPath
import stat
import subprocess
import sys
import urllib.request
import zipfile

BASE = "https://raw.githubusercontent.com/erduo1998-cell/agent-motion/main/downloads/"
# Generated from reviewed sources by scripts/bundles.py
SHA256 = {
    "studio": "3b1521ede66c18a23b30b05ecd3e0f5da6e6db6b87176771357547f6f130e67f",
    "template-library": "26c8e16d7328ecc76d9d1389942b433bd9df563d9b7722ff43b417c5cf0881f9",
    "ai-shots": "14cc2da55f0801129913b903f0709190beccfb9c43837e5d5b553462c5ea64da",
    "story-film": "c4b1c8a5bc77bd82c8501613f9f697e939e52ddf28d0722b8eb0deecb54dc481",
    "paperstage": "4117e31895da6cb488332da448d2efc9f5174e6b870ae59a826ec08adbd09d13"
}


def archive(key, offline):
    filename = key + ".zip"
    if offline:
        data = (offline / filename).read_bytes()
    else:
        with urllib.request.urlopen(BASE + filename, timeout=90) as response:
            data = response.read(64 * 1024 * 1024)
    if hashlib.sha256(data).hexdigest() != SHA256[key]:
        raise ValueError(f"{filename} 校验失败。请重新获取同版安装器和分包，勿改用整仓下载。")
    return data


def unpack(data, target, key):
    """Check the entire plan before writing. Never overwrite even on a concurrent change."""
    planned = {}
    occupied = []
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        for info in z.infolist():
            name = info.filename
            parts = PurePosixPath(name).parts
            if (len(parts) < 2 or parts[0] != key or name != "/".join(parts)
                    or "\\" in name or ":" in name or ".." in parts or info.is_dir()
                    or not stat.S_ISREG(info.external_attr >> 16)):
                raise ValueError("无效的分包路径 " + name)
            file = target.joinpath(*parts[1:])
            if file in planned:
                raise ValueError("分包内有重复文件 " + name)
            for parent in file.parents:
                if parent == target:
                    break
                if parent.is_symlink() or (parent.exists() and not parent.is_dir()):
                    raise ValueError("目标路径冲突 " + str(parent))
            payload = z.read(info)
            if file.is_symlink() or (file.exists() and
                    (not file.is_file() or file.read_bytes() != payload)):
                occupied.append(str(file.relative_to(target)))
            planned[file] = payload
    if not planned or target / "AGENTS.md" not in planned:
        raise ValueError("缺少项目入口")
    if occupied:
        raise ValueError("发现已有同名文件，未写入。请保留原件，在独立空目录安装或先核对差异。\n"
                         + "\n".join(occupied[:10]))
    if key == "studio":
        state = target / ".runtime"
        if state.exists() and not (target / "启动.py").is_file():
            raise ValueError("项目已有其他运行环境。请改用独立空目录。")
        for rel in (".runtime", "work", "素材", "本地素材", "本地素材/字体", "本地素材/配乐参考"):
            f = target / rel
            if f.is_symlink() or (f.exists() and not f.is_dir()):
                raise ValueError("请先核对已有路径 " + str(f))
    count = 0
    for file, payload in planned.items():
        if not file.exists():
            file.parent.mkdir(parents=True, exist_ok=True)
            with file.open("xb") as stream:
                stream.write(payload)
            count += 1
    print(f"{key} · {target} · 新增 {count} 个文件，保留已有文件。", flush=True)


def main():
    p = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    p.add_argument("--target", type=Path, help="项目根目录，默认为当前目录。源码仓内默认在旁边新建项目。")
    p.add_argument("--workflow", choices=[s for s in SHA256 if s != "studio"],
                   help="明确选择一个独立工作流，必须使用单独目录")
    p.add_argument("--from-dir", type=Path, help="只读本地分包目录，不联网下载分包")
    p.add_argument("--files-only", action="store_true", help="仅部署文件，随后手动运行首次配置")
    a = p.parse_args()
    if sys.version_info < (3, 10):
        p.error("请使用 Python 3.10+ 运行安装器。")
    key = a.workflow or "studio"
    dest = a.target or Path.cwd()
    if not a.target and (dest / "workflows/catalog.json").exists():
        dest = dest.parent / ("Agent Motion " + key.title())
    if a.workflow and not a.target:
        p.error("请通过 --target 指定独立于 Studio 的工作流目录。")
    if dest.is_symlink():
        p.error("请选择实际项目目录。")
    target = dest.expanduser().resolve()
    for parent in [target, *target.parents]:
        if (parent / "workflows/catalog.json").exists() and (parent / "scripts/workflows.mjs").exists():
            p.error("请在源码仓之外打开制作项目。")
        if a.workflow and (parent / "启动.py").exists() and (parent / "流程/导演.md").exists():
            p.error("请将可选工作流装在 Studio 之外的独立目录。")
    unpack(archive(key, a.from_dir), target, key)
    if a.workflow:
        print("请单独打开此目录并读取 AGENTS.md。其他流程和 Studio 保持原状。")
    elif a.files_only:
        print("已部署文件。请在项目中运行 python3 -B 启动.py --install 完成配置。")
    else:
        subprocess.run([sys.executable, "-B", "启动.py", "--install"], cwd=target, check=True)
        print("接下来请按「首次使用.md」展示本机样张、保存偏好并检查环境。尚未开始制作。")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, zipfile.BadZipFile, subprocess.CalledProcessError) as e:
        sys.exit(f"配置未完成。{e}")
