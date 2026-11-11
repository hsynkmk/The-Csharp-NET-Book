# WinForms

## What it is

**WinForms** (Windows Forms) is the oldest and simplest .NET desktop UI model — and still one of the most *productive* for the right job. Its model is straightforward: drag controls from a toolbox onto a form in the **visual designer**, set properties, and wire up **event handlers** in code-behind. No XAML, no binding ceremony, no MVVM required. For internal tools, utilities, prototypes, and data-entry apps, WinForms gets you a working UI faster than anything else — and it's fully supported on modern .NET (.NET 10), rock-solid after two decades.

```csharp
public partial class MainForm : Form {
    public MainForm() {
        InitializeComponent();          // designer-generated control setup
    }
    private void saveButton_Click(object sender, EventArgs e) {
        MessageBox.Show($"Hello, {nameButton.Text}!");
    }
}
```

## Why it exists

WinForms is the fastest way to put a working Windows form in front of users: drag controls onto a designer, double-click to handle events, ship. Despite its age it's **open source, fully supported on modern .NET**, and still gaining features. That makes it a pragmatic choice for internal tools, data-entry apps and for modernizing huge legacy codebases without a rewrite.

---

## The designer + event model

WinForms' defining characteristic is the **WYSIWYG designer**: you visually place `Button`, `TextBox`, `DataGridView`, `Label`, etc. on a `Form`, and Visual Studio generates the layout code in a `*.Designer.cs` partial file. You then handle **events** (`Click`, `TextChanged`, `SelectedIndexChanged`) in code-behind. This event-driven, control-centric model is immediate and easy to learn — there's no abstraction between you and the controls.

The trade-off: logic tends to live in **code-behind event handlers**, coupling UI and behavior. That's fine for small tools but doesn't scale to large apps as cleanly as MVVM (next section).

---

## Controls and data binding

WinForms has a solid control library, and a standout for data apps is **`DataGridView`** — a powerful grid for displaying/editing tabular data with minimal code. WinForms also supports **data binding** (simpler than WPF's): bind controls to a `BindingSource` over a `BindingList<T>`/`DataTable`, and the grid/controls reflect the data:

```csharp
var binding = new BindingSource { DataSource = new BindingList<Product>(products) };
dataGridView1.DataSource = binding;
nameTextBox.DataBindings.Add("Text", binding, nameof(Product.Name));
```

`BindingList<T>` (and `INotifyPropertyChanged` on items) propagates changes to bound controls. It's less rich than WPF binding (no templates/converters pipeline of the same depth), but more than enough for forms and grids.

---

## Modern .NET WinForms

On modern .NET, WinForms gains improvements over the old .NET Framework version: better high-DPI support, performance gains, and you can use the **Generic Host / DI** ([Ch17](../17-HostingDIConfig/README.md)) to bootstrap services and resolve forms from the container — bringing dependency injection to WinForms:

```csharp
var host = Host.CreateApplicationBuilder().Build();   // configure services first
ApplicationConfiguration.Initialize();
Application.Run(host.Services.GetRequiredService<MainForm>());
```

This lets even a WinForms app use injected services (data access, HTTP clients, options) instead of `new`-ing dependencies — modernizing the architecture while keeping the productive UI model.

---

## When WinForms is the right call

- **Internal line-of-business tools** — admin panels, data-entry, report viewers where speed-to-build matters more than visual polish.
- **Utilities and prototypes** — quick UIs to wrap a script or demonstrate an idea.
- **Data-heavy CRUD** — `DataGridView` + binding makes tabular editing trivial.
- **Maintaining existing WinForms apps** — fully supported; no need to rewrite a working app.

It's *not* the choice for modern consumer-facing apps (no Fluent design, dated look), heavily custom/animated UIs (WPF/WinUI templating wins), or cross-platform (Windows-only — use Avalonia/MAUI — [01-Comparison.md](01-Comparison.md)).

---

## Applying MVVM-ish patterns (optional)

Although WinForms is event-centric, you *can* improve testability by pushing logic out of event handlers into separate classes (a "presenter" / view-model), keeping the form thin. Full MVVM with binding is possible but less natural than in WPF/WinUI. For small tools, the straightforward event model is fine; for larger WinForms apps, separating logic into presenters (the MVP pattern) aids maintainability and testing ([Ch31 Testing](../31-Testing/README.md)).

---

## .NET 11: modern visual styles for WinForms

WinForms keeps receiving investment. .NET 11 adds an **opt-in modern visual styles mode**, so controls pick up a contemporary Windows look. It also reacts to **system visual and accessibility settings**, supports **deferred form reveal** (show the form once it's fully laid out, with no flicker), and can **suspend painting during bulk updates**. Existing apps are unaffected unless they opt in. See [Chapter 11 §10](../11-ModernFeatures/10-DotNet11.md#client-and-desktop).

---

## What modern .NET added to WinForms

| Version | Addition |
|---|---|
| .NET Core 3.0+ | runs on modern .NET (side-by-side, self-contained, single-file), open source |
| .NET 5–6 | `ApplicationHighDpiMode` / PerMonitorV2 by default, new `Application.SetDefaultFont`, `TaskDialog` |
| .NET 7–8 | **command binding** (`Button.Command`, `CommandParameter`), `DataContext` on controls for MVVM-style binding, binding improvements |
| .NET 9 | **async APIs** (`Control.InvokeAsync`, `Form.ShowAsync`, `TaskDialog.ShowDialogAsync`) and **dark mode** (`Application.SetColorMode(SystemColorMode.Dark)`), both experimental at introduction |
| .NET 11 | opt-in **modern visual styles**, system visual/accessibility settings, deferred form reveal, paint suspension during bulk updates |

Experimental APIs raise `WFO*` diagnostics until they're finalized. Check the current status for your target version.

## Async UI code done right

```csharp
private async void LoadButton_Click(object sender, EventArgs e)   // event handlers are the ONE place async void is OK
{
    LoadButton.Enabled = false;
    try
    {
        var orders = await _api.GetOrdersAsync();          // UI thread is free while awaiting
        ordersGrid.DataSource = orders;                     // resumes on the UI thread (WindowsFormsSynchronizationContext)
    }
    catch (Exception ex)
    {
        MessageBox.Show(this, ex.Message, "Load failed");  // always catch: async void exceptions crash the app
    }
    finally { LoadButton.Enabled = true; }
}

// From a background thread, marshal to the UI thread (.NET 9+):
await this.InvokeAsync(() => statusLabel.Text = "Done");
```

## Hosting, DI and testability

Modern WinForms apps can use the Generic Host. Build a host in `Program.Main`, register forms and services in DI, and resolve the main form:

```csharp
var builder = Host.CreateApplicationBuilder(args);
builder.Services.AddSingleton<IOrderApi, OrderApi>();
builder.Services.AddTransient<MainForm>();
using var host = builder.Build();
ApplicationConfiguration.Initialize();
Application.Run(host.Services.GetRequiredService<MainForm>());
```

Move logic out of the form into services or presenters (MVP or MVVM-ish with command binding) so it can be unit-tested without a UI ([17-HostingDIConfig](../17-HostingDIConfig/README.md)).

---

## Common bugs
### Blocking the UI thread

Long work in an event handler freezes the UI (WinForms is single-UI-threaded). Use `async`/`await` for I/O and `Task.Run` for CPU-bound work, and marshal UI updates back via the form's synchronization context (await resumes on the UI thread, or use `Control.Invoke`).

### Cross-thread control access

Touching a control from a non-UI thread throws (or corrupts). Use `Control.Invoke`/`BeginInvoke` (or `await`, which returns to the UI context) to update controls from background work.

### All logic in code-behind

Stuffing business logic into `*_Click` handlers makes it untestable and tangled. Push logic into separate classes/presenters; keep the form focused on UI.

### High-DPI/scaling issues

Older WinForms apps blur on high-DPI displays. Modern .NET WinForms has improved DPI support — enable per-monitor DPI awareness in the app manifest/config.

### Expecting a modern look

WinForms looks classic, not Fluent. If visual modernity matters, choose WinUI 3/WPF; WinForms trades polish for speed-of-development.

---

## Performance notes

Wrap bulk changes in `SuspendLayout()`/`ResumeLayout()` and `BeginUpdate()`/`EndUpdate()` (ListView, ComboBox, TreeView). Enable `DoubleBuffered` on custom-painted controls to stop flicker. Use virtual mode (`DataGridView.VirtualMode`, `ListView.VirtualMode`) for very large data sets. WinForms doesn't support trimming or Native AOT; ReadyToRun improves startup ([07-Packaging.md](07-Packaging.md)).

## When to use / when to avoid

- **Use** it for internal tools, data-entry and admin apps, quick utilities, and for modernizing existing WinForms codebases in place.
- **Avoid** it for apps that need rich custom visuals, animation, cross-platform reach or touch-first design (WPF, WinUI 3, Avalonia, MAUI).

---

## Summary

- **WinForms** is the oldest, simplest .NET desktop model — a **visual designer** + **event handlers** — and the most **productive** for internal tools, utilities, prototypes, and data-entry/CRUD apps; fully supported on modern .NET.
- Its **designer + event** model is immediate (no XAML/MVVM required) but tends to put logic in **code-behind**; `DataGridView` + simple **data binding** (`BindingSource`/`BindingList<T>`) make tabular data apps trivial.
- Modern .NET WinForms adds better **high-DPI**, performance, and **Generic Host / DI** support — so you can inject services and resolve forms from the container.
- Choose it for **speed and simplicity** (not modern visuals or cross-platform); push logic into **presenters** for larger apps' testability, and keep the **UI thread** unblocked (`async`/`Invoke`).

→ Next: [05-Avalonia.md](05-Avalonia.md)
