# RustDesk 华为平板鼠标滚轮修复

基于 RustDesk 1.5.5 与上游 [PR #17231](https://github.com/rustdesk/rustdesk/pull/17231) 的独立 Android ARM64 构建工程。

**2026-12-09：用户确认在 HUAWEI MatePad 11（DBY-W09）、HarmonyOS 4.2.0 上，外接鼠标实体滚轮已恢复正常。** 这是单台设备的实际反馈；其他型号与固件仍需验证。双指滚动尚未单独确认。

## 安装和构建

应用名：**RustDesk 滚轮测试版**  
包名：`com.carriez.flutter_hbb.wheelfix`

可以与官方 RustDesk 并存。此应用使用测试签名，是社区修复构建，不是 RustDesk 官方发行版。

- 已验证的安装包和对应构建源码位于[成功构建记录](https://github.com/kaihai0609/rustdesk-huawei-wheel-build/actions/runs/48291738145)的 `rustdesk-huawei-wheel-test1` 产物中。Actions 产物保留 30 天。
- 自行构建：在 Actions 中打开 **Build Huawei wheel test APK**，运行 **Run workflow**。使用 Ubuntu、Flutter 3.24.5 和 Java 17；单次任务超时 30 分钟。
- 源码准备脚本校验所有固定输入的 SHA-256。对应版本的官方桥接文件保存在 `vendor/`，避免依赖临时 CI 产物的保存期限。
- 构建仅复用相同 RustDesk 1.5.5 官方 APK 的 Rust 核心和 C++ 运行库，并验证其字节保持一致。Dart 界面和滚轮补丁从源码编译。
- 不需要 RustDesk 官方签名密钥或 GitHub Secrets。每次新 runner 生成的测试签名可能不同，后续自行构建的 APK 可能需要先卸载旧测试版。

## 验证结果

[成功任务](https://github.com/kaihai0609/rustdesk-huawei-wheel-build/actions/runs/48291738145)使用构建提交 `0fd964c28be75d34bb40f574cf0d9424f79258bb`：

- 原版监听器在滚轮回归断言中失败，得到空滚动事件列表。
- 补丁版 5 项测试通过，Dart 静态检查无问题。
- ARM64 release APK 打包成功。
- 官方原生核心完整性、APK 签名、独立包名、ABI 检查通过。
- 下载后的产物 ZIP 完整性及 SHA-256 再次核对通过。
- 用户随后确认上述 DBY-W09 / HarmonyOS 4.2.0 的实体滚轮修复成功。

安装包 `rustdesk-huawei-wheel-test1-arm64.apk`：29,339,788 字节。  
SHA-256：`124323327aab6dd3cb30bca3af8e44ebbb09b23ff553fdf1f3f40fc2dc45b2f8`。  
测试签名证书 SHA-256：`fa149578ace343d495ba3a6475bcf6d1a4dc5dc7d97daa9ba24263f8118e38ae`。

## 来源与改动范围

- 官方基础源码：[RustDesk 1.5.5](https://github.com/rustdesk/rustdesk/tree/1.5.5)。
- 滚轮补丁作者：**Raymond-Specter**；PR 头提交 `d03bbc6f7f998635a13f389d32c41123a13e69c5`。
- `wheel-fix.patch` SHA-256：`535e9c83b570190911e64345cc7412597f03ea4457df6323ee69b44ea58077a2`。
- 桥接文件：官方 CI 任务 `48051958606`；归档 SHA-256：`be25c696fb7427b1d8f3f80de2301d10406d2a401d6cc159198f65687a4afa16`。

唯一修改的现有运行时代码文件是 `flutter/lib/common.dart`：在原有辅助功能触摸转换之前，识别华为产生的特定异常指针序列并转换成滚轮信号。新增识别辅助类和上游回归测试。

其余现有文件改动用于 Android 打包：
- `flutter/android/app/build.gradle`：独立包名、测试签名、匹配的 Maven 依赖定位和原生库完整保留。
- `flutter/android/app/src/main/AndroidManifest.xml`：测试版应用名。
- `flutter/android/gradle.properties`：构建堆内存。

其他现有官方源码经逐文件比较保持一致。已知上游限制：恰好从最后鼠标位置开始的某些 unknown 辅助功能手势可能被识别成滚轮序列。

## 许可证

遵循上游 **GNU AGPL-3.0**，完整文本见 [LICENSE](LICENSE)。保留 RustDesk 及补丁作者的归属；所含第三方组件各自的许可证仍然适用。
