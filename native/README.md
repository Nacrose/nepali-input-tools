# System-wide input methods

The Linux package uses IBus. The macOS and Windows implementations are development previews for native integration testing. They use the same Rust candidate engine as Linux and accept Roman spelling, word selection, corrections, and `.` for `।`. The native keyboard processes text locally. The existing typing guide and Preeti preview are separate from these system-wide adapters.

## macOS

Build with Rust, Python 3.11+, and the Xcode command-line tools.

```sh
sh native/macos/build.sh
```

The build creates a single-architecture `Nepali Phonetic.app` bundle and zip in `target`. Test on Apple Silicon and Intel separately. On a development machine, a locally built input method belongs in `~/Library/Input Methods`. Sign out and back in, open **System Settings → Keyboard → Input Sources**, and add the Nepali source. Remove it from Input Sources and remove the app bundle to uninstall.

The controller uses InputMethodKit for marked text and a native candidate window, requesting Kalimati at 17 pt when installed. For distribution, set `MACOS_SIGN_IDENTITY` to the project's Developer ID Application identity, notarize the zip with the project's Apple account, and staple the resulting ticket to the app before publishing. The default build uses ad-hoc signing for development.

## Windows

Build on Windows 11 or a current Windows build runner with Rust for `x86_64-pc-windows-msvc`, Python, and the Visual Studio C++ desktop workload. In an x64 Developer Command Prompt:

```cmd
native\windows\build.cmd
```

This builds a 64-bit Text Services Framework DLL. For release, sign it with the project's Authenticode identity before registering or packaging it. Use a clean Windows test machine for registration and unregistration. Use an administrator prompt and register the signed DLL from its final protected install location with `regsvr32`. Use `regsvr32 /u` with the same DLL and location to unregister. Add the Nepali profile in **Settings → Time & language → Language & region** and use the normal input-source shortcut to select it. This target covers 64-bit Windows desktop apps. Test a separate 32-bit DLL for 32-bit apps.

## Native release checks

- Type `mero naam `, then choose the second spelling of `din`. Check exact spaces and committed Unicode.
- Verify Backspace, `.` → `।`, `ngga` → `ङ्ग`, Escape, English mode, and changing fields during composition.
- Check password inputs and the native candidate window at different scales and in supported apps.
- Verify clean installation and removal, and test signatures outside the build machine.

[InputMethodKit](https://developer.apple.com/documentation/inputmethodkit) · [macOS notarization](https://developer.apple.com/documentation/security/notarizing-macos-software-before-distribution) · [Windows IME requirements](https://learn.microsoft.com/en-us/windows/apps/develop/input/input-method-editors)
