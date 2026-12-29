import sys
if sys.platform!='darwin':
    raise SystemExit('Mochi Gecko 的桌面程序需要 macOS；Linux 可以运行运动逻辑测试。')
from .app import main
main()
