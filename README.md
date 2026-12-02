# im-history-extract

微信 4.x / QQ NT 本地聊天记录提取的工程笔记 —— 只处理**你自己**的账号、**你自己**的设备。

仓库根目录的 `SKILL.md` 是一份可直接安装的 Agent Skill（任何读取 `SKILL.md` 的 agent 都能用）。它记录的是判断方法与失败谱，不是一键工具：没有可执行密钥，没有账号、wxid、手机号、群名与路径。

---

## 红线（先读这一段）

- 只处理**本人账号、本人设备**。他人的登录态、他人的设备、批量读取他人记录 —— 不做。
- 导出物含第三方发言。自己检索无人过问；**传播、分享、上传云端模型即侵犯他人隐私**。
- 腾讯用户协议禁止第三方工具读取本地库。技术上看不见不等于条款允许，个人备份属灰色地带，风险自负。
- 本仓库不含任何真实 key、salt、wxid、群名或手机号。示例值一律是占位符。

---

## 它解决什么

这类任务真正的难点不在"写个 AES 解密循环"，而在四个判据。四个判据错一个，你会得到一堆自洽的假结论。

**一、微信 4.1+ 不再把 raw key 明文缓存。**
内存里是 `x'<64hex key><32hex salt>'`，但被一段 32 字节 mask 循环 XOR 过。直接正则扫明文 `x'...'` 永远零命中 —— 扫描量从 8 万加到 8,644 万，问题在方向不在算力。

**二、"脚本说 OK"不是成功。**
SQLCipher 页 1 的前 16 字节是 salt 明文，任何按页拼装的脚本都会写出正确的 `SQLite format 3\0`，而第 2 页起仍是密文。判据是**逐页页类型**：合法值只有 `2 / 5 / 10 / 13`。

**三、raw key 直接当 AES 密钥，不要再 PBKDF2。**
只有 HMAC 的 `mac_key` 用 `PBKDF2(raw_key, salt^0x3a, 2, 32)` 派生。把 raw key 再过一遍 KDF，结果是 HMAC 对、页类型全错 —— 这是"key 对但解不开"的头号假象。
另外微信的 HMAC 字段顺序是「密文‖IV‖页号」，与 SQLCipher 文档写的相反。

**四、FTS 索引不是消息全集。**
`message_fts.db` 只能做全文检索，不能当导出源。实测同一会话：FTS 7 条，真实表 193 条，漏 96%。**任何"这个人只说了 N 句"的结论，先确认数据来自真实表。**

---

## 目录

```
SKILL.md                        主文档：流程、判据、坑（约 16k 字）
references/sqlcipher-params.md  参数对照表：微信 3.x/4.x、QQ NT、Electron 客户端
scripts/scan_pii.py             提交前脱敏自检
```

## 快速开始

1. 先读 `SKILL.md` 的「边界」与「核心认知」两节，判断你的版本属于哪一类。
2. 换版本、换平台之前查 `references/sqlcipher-params.md`：page_size / reserve / HMAC / kdf_iter 四项，错一项就解不开。
3. 拿到任何 key 之后，先跑 HMAC 校验，再跑页类型统计，两样都过才整库解。
4. 解完先证明覆盖度：`GROUP BY 会话名` 列出条数与时间跨度，再谈检索。

## 安装为 Skill

```bash
git clone <本仓库地址>
cp -r im-history-extract ~/.agents/skills/im-history-extract
```

放进技能目录后，agent 在遇到"导出自己的微信/QQ 聊天记录"一类任务时会自动加载。

## 提交前自检

```bash
python scripts/scan_pii.py .
```

扫描 Windows 用户路径、wxid、群 ID、手机号、邮箱、年级/校名、长 hex 串（已知公开常量在白名单内）。有命中即退出码 1。

## 适用范围

- 平台：Windows 为主（Windows 的进程内存结构、DPAPI、QQNT 渲染层都写死了）。macOS 的微信 4.x 结构不同，本文档的偏移量不适用。
- 版本：微信 4.1–4.2 实测；QQ NT 2026-11 前后。厂商改结构后，判据仍然有效，偏移量要重新找。
- 不含：iOS/Android 取证、云端数据、他人数据、批量爬取。

## 免责声明

本文档用于个人数据备份与自研究。使用者应自行确认所在司法辖区的法律要求与平台条款。作者不对任何滥用、数据泄露或账号风控后果负责。

## License

MIT

---

## English

Engineering notes on extracting **your own** WeChat 4.x / QQ NT local message databases on Windows.

Not a turnkey tool. It documents the four judgements that decide success or failure: where the key hides after WeChat 4.1 (32-byte XOR mask), how to prove a key actually works (per-page b-tree type, not the file header), why the raw key must not be re-derived through PBKDF2, and why the FTS index is not a message store (96% loss measured).

Scope: own accounts, own devices, Windows only. No keys, wxid, phone numbers, group names, or personal paths are included. Use at your own legal and platform-policy risk.
