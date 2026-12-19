# Windows source

C# source for `windows/RockstarRetryFixed.exe` (v1.2.0). It targets
**.NET Framework 4.0** and uses only framework assemblies.

## Files

- `RockstarRetryFixed.csproj` — project file
- `Program.cs` — WinForms UI, native mouse/keyboard calls, config and monitoring

## Build

On Windows with Visual Studio or MSBuild:

```powershell
dotnet build -c Release -o ..\build\windows
```

On Linux/macOS, a local .NET SDK and the `Microsoft.NETFramework.ReferenceAssemblies.net40`
NuGet package (referenced by the project) are enough:

```bash
dotnet build -c Release -o ../build/windows
```

The built `RockstarRetryFixed.exe` and `RockstarRetryFixed.exe.config` are
copied into `windows/` for packaging.

## Behaviour

Mirrors the Linux port: F9 toggle, Esc emergency stop, yellow-pixel sampling in
a 24x16 box around the cursor, launcher-title check, hover confirmation,
click limit, dry-run mode, click counter and file logging. See
`../windows/README.md` for usage and options.
