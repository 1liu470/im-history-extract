# SQLCipher 参数对照（IM / 客户端本地库）

换版本、换平台、换厂商时，先对这张表。参数错一项就解不开，而且报错往往只是“打不开”。

## 页结构（SQLCipher 4）

```
┌──────────────┬─────────────────────┬──────────────┬──────────────┐
│ salt 16      │ 密文 (page - 16 - reserve) │ IV 16 │ HMAC 64 │   ← 仅第 1 页
└──────────────┴─────────────────────┴──────────────┴──────────────┘
┌───────────────────────┬──────────────┬──────────────┐
│ 密文 (page - reserve)  │ IV 16 │ HMAC 64 │            ← 其余页
└───────────────────────┴──────────────┴──────────────┘
```

- salt 仅第 1 页有，明文写在文件头。
- IV 位于 `page - reserve` 起的 16 字节。
- HMAC 覆盖 = `le32(页号) + 密文 + IV`，比对 `page - hmac_len` 起的区域。
- 解密用 AES-256-CBC、**关掉 padding**（`setAutoPadding(false)`），reserve 区补零。

## 微信

| | 3.x（≤3.8） | 4.x（≥4.0） |
|---|---|---|
| page_size | 1024（部分 4096 混用） | **4096 统一** |
| reserve | 48 | **80** |
| HMAC | SHA1 (20B) | **SHA512 (64B)** |
| KDF 迭代 | 64000 | **256000** |
| KDF 算法 | PBKDF2-SHA1 | **PBKDF2-SHA512** |
| 密钥用法 | 32 字节 raw key 直接用 | **raw key（XOR 解混淆后）直接当 AES 密钥，勿再 PBKDF2** |

4.x 的 mac_key 派生（与 SQLCipher 官方一致）：

```
mac_salt = salt XOR 0x3A
mac_key  = PBKDF2-HMAC-SHA512(enc_key, mac_salt, 2, 32)
```

> **从内存 Config.Cipher 链取到的 32 字节 raw key（XOR 解混淆后）就是 AES 密钥本身，
> 直接 `AES.new(raw_key, ...)`，不要再过 PBKDF2 —— 过了会 HMAC 对但 AES 页类型全错。**
> `kdf_iter 256000` 只在「从 passphrase 派生 per-db key」时才用：
> `PBKDF2-HMAC-SHA512(passphrase, salt, 256000, 32)`。若 `@journeyapps/sqlcipher` 一类驱动
> 拿 passphrase 直接当 key 用则不再派生；实际以 HMAC 能否对上为准。

## QQ NT（Windows）

| 项 | 值 |
|---|---|
| 文件头 | **前 1024 字节自定义头**（`SQLite header 3\0`），剥离后才是 SQLCipher 页 |
| page_size | 4096 |
| reserve | **48** |
| HMAC | **SHA1** |
| kdf_iter | **4000** |
| KDF 算法 | PBKDF2-HMAC-SHA512 |
| 密钥在内存形态 | 明文 `x'<64hex key><32hex salt>'`，**无 XOR** |
| 正文 | protobuf（`c2c_msg_table` / `group_msg_table`），40800/40600 等消息类型 |

`login.db` 的密钥是硬编码在客户端里的固定值，对所有账号相同 —— hook 到它属正常现象，不是目标库。

## 学习通客户端（Electron）

驱动自带 `@journeyapps/sqlcipher`，`PRAGMA cipher_version` = **4.4.2 community**，
默认 page 4096 / kdf_iter 256000。库位于
`%APPDATA%\cxstudy\cxfiles\databases\<uid>\`（`chat_message` / `contacts` / `notice` / `data_cache` / `download`）。

**注意**：该客户端的 `GetDbKey(name)` 是对入参做哈希派生，不是密钥库查询。
独立进程里拿到的是假钥匙 —— 要读这些库，必须在客户端进程内部执行。

## 验证顺序（不要跳过）

1. 用 HMAC 校验密钥（唯一可靠判据）。
2. HMAC 过了再解密页 1，看是否 `SQLite format 3\0`。
3. 两都过了才整库解。

**只靠「解出来的头像 SQLite」当判据是不够的** —— 错的密钥偶尔也可能撞出可读头部，
但过不了 HMAC。反过来也不行：HMAC 对但头部不对，说明 page_size / reserve 选错了。

## 驱动替代方案

- Windows 上 `sqlcipher3-binary` 没有 cp311+ 的 wheel，PyPI 只有 Linux 轮子。
- 优先用**目标客户端自带的那个 `.node`**：N-API 模块（`napi_` 符号数十个以上）
  ABI 稳定，任意 Node 都能加载。`node-pre-gyp` 包装层 patch 掉即可：
  ```js
  // lib/sqlite3-binding.js 原本走 binary.find(...)，改成直接 require 本地二进制
  var binding = require(path.join(__dirname, 'binding', 'napi-v6-win32-x64', 'node_sqlite3.node'));
  ```
- 自己实现也行，但必须能验证：Node 的 `crypto` 足够（`createDecipheriv` +
  `pbkdf2Sync` + `createHmac`），无需任何三方库。
