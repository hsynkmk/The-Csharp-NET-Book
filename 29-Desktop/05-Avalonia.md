# Avalonia

## What it is

**Avalonia** is a mature, open-source UI framework that brings the **XAML + data binding + MVVM** model to **multiple platforms** — Windows, macOS, Linux, and (increasingly) mobile and WebAssembly — from a single codebase. It's not a Microsoft product, but it's conceptually close to WPF/WinUI ([02-WPF.md](02-WPF.md), [03-WinUI3.md](03-WinUI3.md)), so the concepts and much of the architecture transfer directly. For developers who want a *desktop* app that runs beyond Windows and prefer the WPF-style XAML/MVVM approach (rather than MAUI's native-control model — [Ch28](../28-MAUI/README.md)), Avalonia is the leading choice.

```xml
<Window xmlns="https://github.com/avaloniaui"
        xmlns:x="http://schemas.microsoft.com/winfx/2006/xaml"
        x:Class="MyApp.MainWindow" Title="Avalonia Demo">
    <StackPanel Margin="16" Spacing="8">
        <TextBlock Text="{Binding Greeting}" FontSize="20" />
        <Button Content="Click" Command="{Binding ClickCommand}" />
    </StackPanel>
</Window>
```

## Why it exists

Microsoft's desktop frameworks are Windows-only (WPF, WinUI, WinForms) or mobile-first (MAUI, which has no Linux support). Teams that need **one XAML desktop app on Windows, macOS and Linux**, often porting WPF skills or code, needed another option. Avalonia fills that gap: an open-source (MIT), WPF-inspired framework that draws its own UI with Skia, so it looks and behaves the same everywhere.

---

## Why Avalonia (vs WPF/WinUI/MAUI)

| | WPF / WinUI 3 | **Avalonia** | MAUI |
|---|---|---|---|
| Platforms | Windows only | **Win/macOS/Linux** (+ mobile/web) | mobile + desktop |
| UI model | XAML + MVVM | **XAML + MVVM** (WPF-like) | XAML + MVVM (native controls) |
| Rendering | native/DirectX | **own renderer (Skia)** — consistent across OSes | native widgets per platform |
| Vendor | Microsoft | **open source / community** | Microsoft |

Avalonia **draws its own controls** (via Skia) rather than wrapping each OS's native widgets — so the app looks **identical across platforms** (like Flutter's approach), which is a feature (consistency) or a trade-off (not pixel-native per OS) depending on your goal. This contrasts with MAUI, which maps to **native** controls per platform ([Ch28 §01](../28-MAUI/01-Overview.md)). For a consistent, themeable desktop UI across Win/macOS/Linux, Avalonia's self-rendered approach is ideal.

---

## WPF-like, but its own framework

Avalonia deliberately resembles WPF — styles, control templates, data binding, `Grid`/`StackPanel` layouts, MVVM — so WPF developers feel at home and view-models port easily. Differences to note:

- **Styling** uses a CSS-like selector syntax (more powerful/flexible than WPF's style targeting in some ways).
- **Compiled bindings** (`x:CompileBindings` / `x:DataType`) give type-checked, fast bindings (like WinUI's `{x:Bind}`).
- Its **own XAML namespace** and some control/API name differences.
- A vibrant OSS ecosystem and tooling (the Avalonia templates, the previewer).

The upshot: if you know WPF/WinUI MVVM, you're ~90% of the way to Avalonia; the remaining 10% is its specific XAML/styling dialect.

---

## MVVM and the shared foundation

Avalonia uses the same MVVM stack as the rest of this part — **CommunityToolkit.Mvvm** (`[ObservableProperty]`, `[RelayCommand]`, `ObservableObject`) for boilerplate-free view-models, `ObservableCollection<T>` for lists, commands bound to controls, and **Generic Host / DI** ([Ch17](../17-HostingDIConfig/README.md), [Ch28 §06–07](../28-MAUI/06-MVVM.md)) for services. Because the pattern is identical, **view-models and application logic are portable** between Avalonia and WPF/WinUI — you can target Avalonia for cross-platform reach while reusing the same logic layer ([01-Comparison.md](01-Comparison.md)).

---

## When to choose Avalonia

- **Cross-platform desktop** (Linux + macOS + Windows) with a single XAML/MVVM codebase — its sweet spot.
- You want **consistent UI** across OSes (self-rendered) rather than per-OS native look.
- You're a **WPF developer** needing cross-platform reach and want familiar concepts.
- Open-source preference / no dependency on Microsoft's first-party desktop frameworks.

Reach for **MAUI** instead if you need **mobile** as the primary target with **native** platform look; reach for **WPF/WinUI** if you're **Windows-only** and want first-party/Fluent. Avalonia fills the "WPF-style, but cross-platform desktop" gap.

---

## A minimal Avalonia view with compiled bindings

```xml
<!-- MainWindow.axaml -->
<Window xmlns="https://github.com/avaloniaui"
        xmlns:x="http://schemas.microsoft.com/winfx/2006/xaml"
        xmlns:vm="using:MyApp.ViewModels"
        x:Class="MyApp.Views.MainWindow"
        x:DataType="vm:MainViewModel" x:CompileBindings="True"
        Title="Orders">
  <StackPanel Margin="16" Spacing="8">
    <TextBox Text="{Binding Search}" Watermark="Search…"/>
    <Button Content="Load" Command="{Binding LoadCommand}"/>
    <ListBox ItemsSource="{Binding Orders}"/>
  </StackPanel>
</Window>
```

```csharp
public partial class MainViewModel : ObservableObject      // CommunityToolkit.Mvvm works unchanged
{
    [ObservableProperty] private string _search = "";
    public ObservableCollection<string> Orders { get; } = [];
    [RelayCommand] private async Task LoadAsync() { /* ... */ }
}
```

`x:DataType` plus `x:CompileBindings="True"` make the bindings compile-time checked and reflection-free. You get errors at build time, it's faster, and it's trim/AOT friendly.

## Differences from WPF that bite when porting

- **Styling is CSS-like**: selectors (`Button.primary:pointerover`) instead of WPF `Style TargetType` plus triggers. There are **no triggers**; use selectors and pseudo-classes.
- Files are `.axaml`, the namespace is `https://github.com/avaloniaui`, and property names sometimes differ (`ItemsSource`, `Watermark`, `IsVisible` instead of `Visibility`).
- Dependency properties become **`StyledProperty` / `DirectProperty`** (`AvaloniaProperty.Register<...>`).
- For large WPF codebases, **Avalonia XPF** (a commercial product from the Avalonia team) runs existing WPF apps cross-platform with minimal changes.

## Deployment

Avalonia 11+ supports **Native AOT** and trimming when you use compiled bindings and avoid reflection-heavy libraries. Package per OS: MSIX/installers on Windows, `.app` bundles (notarized) on macOS, AppImage/Flatpak/deb on Linux ([07-Packaging.md](07-Packaging.md)).

---

## Common bugs
### Expecting pixel-native per-OS look

Avalonia **draws** its controls (Skia), so the app looks consistent everywhere — not like each OS's native widgets. If platform-native appearance is required, use MAUI (native controls) instead.

### Assuming WPF XAML is identical

It's WPF-*like*, not WPF. The namespace, styling selector syntax, and some controls/APIs differ. Porting WPF XAML needs adjustment (though view-models port cleanly).

### Forgetting compiled bindings

Like WinUI's `{x:Bind}`, Avalonia supports compiled bindings (`x:DataType`/`CompileBindings`) for speed and compile-time checking. Reflection bindings work but are slower and fail silently — prefer compiled.

### Treating it as unsupported because it's not Microsoft

Avalonia is mature, widely used, and actively maintained (commercial backing/support available). Being OSS/non-Microsoft isn't a maturity concern here.

---

## Performance notes

Skia rendering is GPU-accelerated where available and consistent across platforms. Use virtualization (`ItemsRepeater`, virtualizing panels) for long lists, compiled bindings everywhere, and keep the UI thread free (`Dispatcher.UIThread.InvokeAsync` to marshal back).

## When to use / when to avoid

- **Use** it for desktop apps that must run on Windows, macOS and Linux, especially with WPF/XAML experience on the team.
- **Avoid** it when Windows-native look and APIs matter most (WinUI 3), or when mobile is the main target and you want native controls (MAUI).

---

## Summary

- **Avalonia** brings **WPF-style XAML + binding + MVVM** to **cross-platform desktop** (Windows/macOS/Linux, plus mobile/web) from one codebase — an open-source framework, conceptually close to WPF/WinUI so concepts and view-models transfer.
- It **draws its own controls** (Skia), giving a **consistent look across all platforms** (vs MAUI's per-platform **native** controls) — consistency as a feature/trade-off.
- It's WPF-*like* with its own dialect: CSS-like styling selectors, **compiled bindings** (`x:DataType`), its own namespace and some API differences; uses the same **CommunityToolkit.Mvvm + Generic Host DI** stack, so **logic is portable**.
- **Choose Avalonia** for cross-platform *desktop* with a WPF-style model and consistent UI; choose **MAUI** for mobile-first native, **WPF/WinUI** for Windows-only first-party.

→ Next: [06-Performance.md](06-Performance.md)
