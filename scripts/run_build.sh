#!/bin/bash
# 可恢复的增量内核构建：断掉就重跑 make（增量），出现真实编译错误才停
# 目录约定（默认 W=/home/user/kbuild）：
#   $W/kernel   已打补丁的内核源码树（内含 SukiSU -> ../SukiSU 软链、drivers/kernelsu -> ../SukiSU/kernel）
#   $W/SukiSU   SukiSU-Nova 源码
# 依赖：llvm-13(clang-13) + ccache + aarch64-linux-gnu 交叉工具链
W=${W:-/home/user/kbuild}
K=$W/kernel
LOG=$W/build.log
OPT="CC=clang CROSS_COMPILE=aarch64-linux-gnu- CLANG_TRIPLE=aarch64-linux-gnu- LD=ld.lld STRIP=llvm-strip AS=clang AR=llvm-ar NM=llvm-nm OBJCOPY=llvm-objcopy OBJDUMP=llvm-objdump CONFIG_NO_ERROR_ON_MISMATCH=y"

mkdir -p "$W/shim"
printf '#!/bin/sh\nexec /usr/bin/ccache /usr/lib/llvm-13/bin/clang "$@"\n' > "$W/shim/clang"
chmod +x "$W/shim/clang"
cd "$K" || exit 1
export PATH=$W/shim:/usr/lib/llvm-13/bin:$PATH
export CCACHE_DIR=$W/.ccache CCACHE_MAXSIZE=6G

for i in 1 2 3 4 5 6 7 8 9 10; do
  START=$(wc -l < "$LOG" 2>/dev/null || echo 0)
  touch /tmp/.roundstart
  echo "===== round $i  $(date +%H:%M:%S) =====" >> "$LOG"
  make -j2 O=out ARCH=arm64 $OPT >> "$LOG" 2>&1
  if [ -f out/arch/arm64/boot/Image.gz ] && [ out/arch/arm64/boot/Image.gz -nt /tmp/.roundstart ]; then
    echo "===== BUILD OK $(date +%H:%M:%S) =====" >> "$LOG"
    echo OK > "$W/.status"
    exit 0
  fi
  if tail -n +$((START+1)) "$LOG" | grep -qE "error:|Error [0-9]"; then
    echo "===== BUILD FAILED $(date +%H:%M:%S) =====" >> "$LOG"
    echo FAILED > "$W/.status"
    exit 1
  fi
  echo FAILED > "$W/.status"
done