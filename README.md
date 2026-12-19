# Redmi Note 10 Pro (chopin) SukiSU-Nova 内核 · boot 镜像构建

支持**红米 Note 10 Pro 5G（chopin / POCO X3 GT）编译 boot 镜像**的 Linux 4.14.186 非 GKI 内核改动包，
内核态集成 **SukiSU-Nova（builtin-new 分支）** 与 **SUSFS v2.4.0**。

## 设备与内核信息

| 项目 | 信息 |
|---|---|
| 机型 | Redmi Note 10 Pro 5G（chopin，MT6891 天玑1100，M2104K10AC） |
| 系统 | MIUI 14 / Android 13 |
| 内核 | Linux 4.14.186（非 GKI） |
| Root 方案 | SukiSU-Nova `builtin-new`（内核态 KernelSU，管理器 SukiSU Ultra，包名 `com.sukisu.nova`） |
| 隐藏方案 | SUSFS v2.4.0（内联 hook，无需刷 susfs 模块） |
| 真实内核串 | `4.14.186-B站by吴风数码` |
| 原厂伪装基线 | `4.14.186-gaa24d707761c` / `#1 SMP PREEMPT Thu Nov 2 16:13:34 UTC 2023` |

## 最后版本（修复27）改动内容

- **SUSFS uname 伪装持久化**：配置伪装时内核把 release/version 写入 `/data/adb/ksu/.susfs_uname`，
  开机在 `/data` 挂载后由内核自动重载并生效（`on_post_fs_data` + sucompat fallback），
  不再依赖 `/data/adb/modules/susfs_manager` 自启动模块，**重启不丢**。
- **动态管理器持久化**：`/data/adb/ksu/.dynamic_managers` 开机自动恢复，开启后重启不会变回已禁用。
- **槽位信息可读**：打包脚本从原厂 boot 提取明文 `Linux version` banner 并注入 boot 镜像填充区，
  管理器 SuSFS“槽位信息”可自动读出原厂 Uname 值与构建时间（管理器只能对明文 `strings`，解不开 gzip 内核）。
- **完整 uname 伪装**：`uname`、`/proc/version`、`/proc/sys/kernel/osrelease`、`/proc/sys/kernel/version`
  全部返回原厂基线；真实内核串仍是 `4.14.186-B站by吴风数码`。
- **SukiSU-Nova 4.14 适配**：手动 hook（execve / faccessat / newfstatat / reboot 等），
  修复内置内核收不到 supercall 事件导致 grant / 持久化不生效的问题。
- **4.14 + MTK + clang-13 编译兼容修复**。

## 仓库内容（精简代码包）

```
patches/
  01-kernel-chopin-4.14-sukisu-susfs.patch   内核树改动（含新增 fs/susfs.c 等，36 个文件）
  02-sukisu-nova-builtin-new.patch           SukiSU-Nova 改动（12 个文件）
scripts/
  run_build.sh    可恢复的本地增量编译脚本（clang-13 + ccache）
  mkboot.py       boot 镜像打包脚本（含原厂 banner 注入）
```

补丁基线：

- 内核：`ChopinKernels/android_kernel_chopin_android_T` 分支 `T`，提交 `0647a49c9`
- SukiSU-Nova：`SukiSU-Nova/SukiSU-Nova` 分支 `builtin-new`，提交 `5a3ec414`

## 编译 boot 镜像

```bash
# 1. 内核源码 + 补丁
git clone -b T https://github.com/ChopinKernels/android_kernel_chopin_android_T kernel
cd kernel
git apply ../patches/01-kernel-chopin-4.14-sukisu-susfs.patch

# 2. SukiSU-Nova 源码 + 补丁（放在内核树同级目录 SukiSU）
git clone -b builtin-new https://github.com/SukiSU-Nova/SukiSU-Nova ../SukiSU
git -C ../SukiSU apply ../patches/02-sukisu-nova-builtin-new.patch
ln -sfn ../SukiSU/kernel drivers/kernelsu
ln -sfn ../SukiSU SukiSU
#   drivers/Makefile 已含 obj-$(CONFIG_KSU) += kernelsu/，drivers/Kconfig 已含 source "drivers/kernelsu/Kconfig"

# 3. 生成配置并编译（clang-13 / aarch64-linux-gnu- 交叉工具链）
export PATH=<clang-13>/bin:$PATH
OPT="CC=clang CROSS_COMPILE=aarch64-linux-gnu- CLANG_TRIPLE=aarch64-linux-gnu- \
LD=ld.lld STRIP=llvm-strip AS=clang AR=llvm-ar NM=llvm-nm OBJCOPY=llvm-objcopy \
OBJDUMP=llvm-objdump CONFIG_NO_ERROR_ON_MISMATCH=y"
make O=out ARCH=arm64 $OPT chopin_user_defconfig
make -j$(nproc) O=out ARCH=arm64 $OPT

# 4. 打包 boot 镜像（需要原厂 boot.img 作骨架）
STOCK_BOOT=/path/to/stock_boot.img python3 ../scripts/mkboot.py out/arch/arm64/boot/Image.gz chopin-SUSFS2-修复27.img "修复27"
```

说明：`out/.config` 中 `CONFIG_LOCALVERSION="-gaa24d707761c"`，对外汇报的版本串由
`init/version.c` 的 `KSU_STOCK_UTS_RELEASE` 固定为 `4.14.186-B站by吴风数码`，
再由 SUSFS uname 伪装回原厂 `4.14.186-gaa24d707761c`。

## 刷入方法

> Release 附件下载后文件名为 `chopin-SUSFS2-fix27.img`，改回 `chopin-SUSFS2-修复27.img` 即可（内容一致，下文按中文名书写）。

```bash
# 解锁 BL 并备份原厂 boot 分区后
fastboot flash boot chopin-SUSFS2-修复27.img
fastboot reboot
```

或在 root 下（确保镜像与当前槽位一致）：

```bash
dd if=/sdcard/chopin-SUSFS2-修复27.img of=/dev/block/by-name/boot_a   # 或 boot_b
```

## 发布

Release 附件：`chopin-SUSFS2-fix27.img`（即 `chopin-SUSFS2-修复27.img`，GitHub 附件名不支持中文，故用 fix27）

- 大小：134,217,728 字节（128 MB）
- SHA256：`9EF0AF0A61BE230DA06A7B03C6B028BF366C976DD03B1CFC34DDECAD913CE061`

刷入后进入管理器 → SuSFS → 填写原厂 Uname 值（`4.14.186-gaa24d707761c`）与构建时间
（`#1 SMP PREEMPT Thu Nov 2 16:13:34 UTC 2023`）→ 应用/保存一次，之后重启自动保持。

## 致谢

- 内核源码：[ChopinKernels](https://github.com/ChopinKernels/android_kernel_chopin_android_T)（小米开源）
- Root：[SukiSU-Nova](https://github.com/SukiSU-Nova/SukiSU-Nova)
- SUSFS：[simonpunk/susfs4ksu](https://git.code.sf.net/p/susfs4ksu/git)
- 编译兼容修复参考：[JackA1ltman/NonGKI_Kernel_Build_2nd](https://github.com/JackA1ltman/NonGKI_Kernel_Build_2nd)、[QingMing-S/chopin-kernel-susfs](https://github.com/QingMing-S/chopin-kernel-susfs)

均为 GPL 系许可，二次分发请保留版权信息。