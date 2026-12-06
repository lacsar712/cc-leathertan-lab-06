# 皮革鞣制台 · cc-leathertan-lab

其他垂类 · 皮革鞣制台（从零新建，禁同皮换骨）。

- 端口：**14600**
- 栈：litestar
- 导航壳：left / 主题 tanbark
- 主链：生皮点收 → 浸灰脱毛 → 软化浸酸 → 鞣制转鼓 → 中和复鞣 → 染色加脂 → 干燥定型 → 出厂鞣制签
- 登录：`dispatcher` / `leathertan`；`observer` / `leathertan`
- 禁同骨：轧染色牢度/硫变仪/层压抽真空/奶酪盐渍/渥堆翻堆/宝石切向/钟表游丝
- 15 切口：`题库/leathertan_15切口规划_20261206.md`

```powershell
cd claude-workspace/scripts
python _smoke_lab_access.py --dir ..\cc-leathertan-lab --keep-up
```
