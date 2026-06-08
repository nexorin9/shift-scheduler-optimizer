"""pytest配置文件"""

import sys
from pathlib import Path

# 将项目根目录添加到 Python 路径，使 src.shift_scheduler 可用
root_dir = Path(__file__).parent
sys.path.insert(0, str(root_dir))