"""One-shot restructure: interleave DotNetBook/ into the root book.

Usage:  python -I scripts/restructure.py [--dry-run]

* Every .md file of both books gets a new path (MAPPING below).
* Files that must later be merged by hand get a `__MERGE-<tag>` suffix
  (a file `X__MERGE-tag.md` is to be folded into `X.md`; a file whose
  name starts with `_` is to be dissolved into several files of its folder).
* All relative markdown links are re-resolved against the OLD layout and
  rewritten to the NEW layout. Links that point at a __MERGE file are
  redirected to its merge target (or the folder README for `_` files).
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
from pathlib import PurePosixPath as P

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DNB = "DotNetBook"
DRY = "--dry-run" in sys.argv

# ---------------------------------------------------------------- mapping
# Chapter-level moves: old folder -> new folder (all files keep their name
# unless overridden in FILE_MOVES).
ROOT_CHAPTERS = {
    "00-Introduction": "00-Introduction",
    "01-Fundamentals": "01-Fundamentals",
    "02-OOP": "02-OOP",
    "03-TypeSystem": "03-TypeSystem",
    "04-Generics": "04-Generics",
    "05-DelegatesEvents": "05-DelegatesEvents",
    "06-LINQ": "06-LINQ",
    "07-Collections": "07-Collections",
    "08-Concurrency": "08-Concurrency",
    "09-MemoryPerformance": "09-MemoryPerformance",
    "10-AdvancedLanguage": "10-AdvancedLanguage",
    "11-ModernFeatures": "11-ModernFeatures",
    "12-Reflection": "13-Reflection",
    "13-IO": "15-IO",
    "14-InteropAOT": "16-InteropAOT",
    "15-BuildTooling": "30-BuildTooling",
    "16-Testing": "31-Testing",
    "17-BestPractices": "36-BestPractices",
    "18-Study": "37-Study",
}
DNB_CHAPTERS = {
    "00-Overview": "00-Introduction",
    "01-Runtime": "12-Runtime",
    "02-BCL": "14-BCL",
    "03-HostingAndDI": "17-HostingDIConfig",
    "04-AspNetCore": "18-AspNetCore",
    "05-EFCore": "19-EFCore",
    "06-DataAndCaching": "20-DataAndCaching",
    "07-Messaging": "24-Messaging",
    "08-BackgroundProcessing": "25-BackgroundProcessing",
    "09-NetworkingAndHttp": "21-NetworkingHttp",
    "10-Identity": "23-Security",
    "11-Resilience": "22-Resilience",
    "12-Observability": "26-Observability",
    "13-Configuration": "17-HostingDIConfig",
    "14-Blazor": "27-Blazor",
    "15-MAUI": "28-MAUI",
    "16-Desktop": "29-Desktop",
    "17-Testing": "31-Testing",
    "18-Aspire": "33-Aspire",
    "19-Deployment": "34-Deployment",
    "20-AzureIntegration": "35-Azure",
    "21-Performance": "32-Performance",
    "22-BestPractices": "36-BestPractices",
    "23-Study": "37-Study",
}

M = "__MERGE-"  # merge marker

# Per-file overrides. Keys are OLD paths ("DotNetBook/..." for DNB files),
# values are NEW paths.
FILE_MOVES = {
    # --- root files that change chapter
    "15-BuildTooling/08-Profiling.md": f"32-Performance/_Profiling{M}root.md",
    "16-Testing/07-BenchmarkDotNet.md": f"32-Performance/02-BenchmarkDotNet{M}root.md",
    "14-InteropAOT/06-PublishProfiles.md": f"34-Deployment/01-PublishModes{M}root.md",

    # --- 00-Overview -> 00-Introduction (appended after root 01-05)
    "DotNetBook/00-Overview/01-WhatIsDotNet.md": "00-Introduction/06-WhatIsDotNet.md",
    "DotNetBook/00-Overview/02-History.md": "00-Introduction/07-DotNetHistory.md",
    "DotNetBook/00-Overview/03-Runtimes.md": "00-Introduction/08-RuntimesAndSDKs.md",
    "DotNetBook/00-Overview/04-WhatsInTheBox.md": "00-Introduction/09-WhatsInTheBox.md",
    "DotNetBook/00-Overview/05-EcosystemMap.md": f"00-Introduction/02-DotNetEcosystem{M}dnb.md",
    "DotNetBook/00-Overview/README.md": f"00-Introduction/README{M}dnb.md",
    "DotNetBook/00-Overview/Questions.md": f"00-Introduction/Questions{M}dnb.md",
    "DotNetBook/00-Overview/Coding.md": f"00-Introduction/Coding{M}dnb.md",

    # --- 01-Runtime -> 12-Runtime (+ pieces elsewhere)
    "DotNetBook/01-Runtime/01-CoreCLRArchitecture.md": "12-Runtime/01-CoreCLRArchitecture.md",
    "DotNetBook/01-Runtime/02-JIT.md": "12-Runtime/02-JIT.md",
    "DotNetBook/01-Runtime/05-TypeSystem.md": "12-Runtime/03-RuntimeTypeSystem.md",
    "DotNetBook/01-Runtime/06-Assemblies.md": "12-Runtime/04-Assemblies.md",
    "DotNetBook/01-Runtime/07-Metadata.md": "12-Runtime/05-Metadata.md",
    "DotNetBook/01-Runtime/03-NativeAOT.md": f"16-InteropAOT/04-NativeAOT{M}dnb-runtime.md",
    "DotNetBook/01-Runtime/04-GCDeepDive.md": f"09-MemoryPerformance/02-GarbageCollection{M}dnb.md",
    "DotNetBook/01-Runtime/08-Threading.md": "08-Concurrency/18-ThreadPoolInternals.md",
    "DotNetBook/01-Runtime/09-PInvokeInternals.md": "16-InteropAOT/06-PInvokeInternals.md",

    # --- 02-BCL -> 14-BCL (+ pieces elsewhere)
    "DotNetBook/02-BCL/01-Strings.md": f"01-Fundamentals/03-StringsAndChars{M}dnb.md",
    "DotNetBook/02-BCL/02-Numerics.md": "14-BCL/01-Numerics.md",
    "DotNetBook/02-BCL/03-CollectionsDeep.md": "07-Collections/13-SpecializedCollections.md",
    "DotNetBook/02-BCL/04-IO.md": f"15-IO/01-FileSystem{M}dnb.md",
    "DotNetBook/02-BCL/05-Serialization.md": f"15-IO/05-SystemTextJson{M}dnb.md",
    "DotNetBook/02-BCL/06-DateTimeAndTime.md": "14-BCL/02-DateTimeAndTime.md",
    "DotNetBook/02-BCL/07-Globalization.md": f"15-IO/08-Globalization{M}dnb.md",
    "DotNetBook/02-BCL/08-Diagnostics.md": "14-BCL/03-Diagnostics.md",
    "DotNetBook/02-BCL/09-Reflection.md": f"13-Reflection/01-ReflectionBasics{M}dnb.md",
    "DotNetBook/02-BCL/10-Net.md": "21-NetworkingHttp/01-SystemNet.md",
    "DotNetBook/02-BCL/11-Cryptography.md": "14-BCL/04-Cryptography.md",
    "DotNetBook/02-BCL/12-Threading.md": f"08-Concurrency/_BCLThreading{M}dnb.md",
    "DotNetBook/02-BCL/13-MemoryPrimitives.md": f"09-MemoryPerformance/_MemoryPrimitives{M}dnb.md",

    # --- 03-HostingAndDI + 13-Configuration -> 17-HostingDIConfig
    "DotNetBook/03-HostingAndDI/07-Configuration.md": f"17-HostingDIConfig/07-IConfiguration{M}dnb-hosting.md",
    "DotNetBook/03-HostingAndDI/08-Options.md": f"17-HostingDIConfig/11-Options{M}dnb-hosting.md",
    "DotNetBook/03-HostingAndDI/09-LoggingPrimer.md": "17-HostingDIConfig/14-LoggingPrimer.md",
    "DotNetBook/03-HostingAndDI/10-Validation.md": f"17-HostingDIConfig/12-OptionsValidation{M}dnb-hosting.md",
    "DotNetBook/13-Configuration/01-IConfiguration.md": "17-HostingDIConfig/07-IConfiguration.md",
    "DotNetBook/13-Configuration/02-Providers.md": "17-HostingDIConfig/08-ConfigProviders.md",
    "DotNetBook/13-Configuration/03-Layering.md": "17-HostingDIConfig/09-ConfigLayering.md",
    "DotNetBook/13-Configuration/04-Reload.md": "17-HostingDIConfig/10-ConfigReload.md",
    "DotNetBook/13-Configuration/05-Options.md": "17-HostingDIConfig/11-Options.md",
    "DotNetBook/13-Configuration/06-Validation.md": "17-HostingDIConfig/12-OptionsValidation.md",
    "DotNetBook/13-Configuration/07-Secrets.md": "17-HostingDIConfig/13-Secrets.md",
    "DotNetBook/13-Configuration/README.md": f"17-HostingDIConfig/README{M}dnb-config.md",
    "DotNetBook/13-Configuration/Questions.md": f"17-HostingDIConfig/Questions{M}dnb-config.md",
    "DotNetBook/13-Configuration/Coding.md": f"17-HostingDIConfig/Coding{M}dnb-config.md",

    # --- 04-AspNetCore internal duplicates
    "DotNetBook/04-AspNetCore/15-OutputCaching.md": f"20-DataAndCaching/06-OutputCaching{M}dnb-aspnet.md",
    "DotNetBook/04-AspNetCore/16-HealthChecks.md": f"26-Observability/10-HealthChecks{M}dnb-aspnet.md",

    # --- 09-NetworkingAndHttp -> 21 (renumbered after 01-SystemNet)
    "DotNetBook/09-NetworkingAndHttp/01-HttpClient.md": "21-NetworkingHttp/02-HttpClient.md",
    "DotNetBook/09-NetworkingAndHttp/02-IHttpClientFactory.md": "21-NetworkingHttp/03-IHttpClientFactory.md",
    "DotNetBook/09-NetworkingAndHttp/03-DelegatingHandlers.md": "21-NetworkingHttp/04-DelegatingHandlers.md",
    "DotNetBook/09-NetworkingAndHttp/04-Resilience.md": f"22-Resilience/02-Polly{M}dnb-http.md",
    "DotNetBook/09-NetworkingAndHttp/05-Authentication.md": "21-NetworkingHttp/05-Authentication.md",
    "DotNetBook/09-NetworkingAndHttp/06-Sockets.md": "21-NetworkingHttp/06-Sockets.md",
    "DotNetBook/09-NetworkingAndHttp/07-gRPC.md": "21-NetworkingHttp/07-gRPC.md",
    "DotNetBook/09-NetworkingAndHttp/08-SignalR.md": "21-NetworkingHttp/08-SignalR.md",
    "DotNetBook/09-NetworkingAndHttp/09-WebSockets.md": "21-NetworkingHttp/09-WebSockets.md",
    "DotNetBook/09-NetworkingAndHttp/10-Pipelines.md": f"15-IO/03-Pipelines{M}dnb.md",

    # --- 10-Identity crypto policy folds into BCL crypto
    "DotNetBook/10-Identity/10-Cryptography.md": f"14-BCL/04-Cryptography{M}dnb-identity.md",

    # --- 17-Testing -> 31-Testing
    "DotNetBook/17-Testing/01-xUnitDeep.md": f"31-Testing/01-xUnit{M}dnb.md",
    "DotNetBook/17-Testing/02-NUnitMSTest.md": f"31-Testing/02-NUnitMSTest{M}dnb.md",
    "DotNetBook/17-Testing/03-Mocking.md": f"31-Testing/03-Mocking{M}dnb.md",
    "DotNetBook/17-Testing/04-FluentAssertions.md": f"31-Testing/04-Assertions{M}dnb.md",
    "DotNetBook/17-Testing/05-IntegrationTests.md": f"31-Testing/05-IntegrationTesting{M}dnb.md",
    "DotNetBook/17-Testing/06-TestContainers.md": "31-Testing/08-TestContainers.md",
    "DotNetBook/17-Testing/07-Bunit.md": "31-Testing/09-bUnit.md",
    "DotNetBook/17-Testing/08-BenchmarkDotNet.md": f"32-Performance/02-BenchmarkDotNet{M}dnb-testing.md",
    "DotNetBook/17-Testing/09-PropertyBased.md": f"31-Testing/06-PropertyBased{M}dnb.md",
    "DotNetBook/17-Testing/10-TestStrategy.md": "31-Testing/07-TestStrategy.md",
    "DotNetBook/17-Testing/README.md": f"31-Testing/README{M}dnb.md",
    "DotNetBook/17-Testing/Questions.md": f"31-Testing/Questions{M}dnb.md",
    "DotNetBook/17-Testing/Coding.md": f"31-Testing/Coding{M}dnb.md",

    # --- 19-Deployment -> 34
    "DotNetBook/19-Deployment/06-NativeAOT.md": f"16-InteropAOT/04-NativeAOT{M}dnb-deploy.md",
    "DotNetBook/19-Deployment/07-Trimming.md": f"16-InteropAOT/05-Trimming{M}dnb.md",
    "DotNetBook/19-Deployment/08-ReadyToRun.md": "34-Deployment/06-ReadyToRun.md",
    "DotNetBook/19-Deployment/09-CICD.md": "34-Deployment/07-CICD.md",
    "DotNetBook/19-Deployment/10-AppService.md": f"35-Azure/02-AppService{M}dnb-deploy.md",

    # --- 22-BestPractices appended after root 01-14
    "DotNetBook/22-BestPractices/01-SolutionLayout.md": "36-BestPractices/15-SolutionLayout.md",
    "DotNetBook/22-BestPractices/02-DomainPersistence.md": "36-BestPractices/16-DomainPersistence.md",
    "DotNetBook/22-BestPractices/03-RepositoryUnitOfWork.md": "36-BestPractices/17-RepositoryUnitOfWork.md",
    "DotNetBook/22-BestPractices/04-CQRS.md": "36-BestPractices/18-CQRS.md",
    "DotNetBook/22-BestPractices/05-DomainEvents.md": "36-BestPractices/19-DomainEvents.md",
    "DotNetBook/22-BestPractices/06-VerticalSlices.md": "36-BestPractices/20-VerticalSlices.md",
    "DotNetBook/22-BestPractices/07-MultiTenancy.md": "36-BestPractices/21-MultiTenancy.md",
    "DotNetBook/22-BestPractices/08-FeatureFlags.md": "36-BestPractices/22-FeatureFlags.md",
    "DotNetBook/22-BestPractices/09-Versioning.md": "36-BestPractices/23-Versioning.md",
    "DotNetBook/22-BestPractices/10-AntiPatterns.md": "36-BestPractices/24-ArchitectureAntiPatterns.md",
    "DotNetBook/22-BestPractices/11-CodeOrganization.md": "36-BestPractices/25-CodeOrganization.md",
    "DotNetBook/22-BestPractices/12-AsyncIdiomsAtScale.md": f"36-BestPractices/05-AsyncIdioms{M}dnb.md",

    # --- 23-Study -> 37-Study
    "DotNetBook/23-Study/00-Platform-Overview.md": "37-Study/30-Platform-Overview.md",
    "DotNetBook/23-Study/01-Runtime-GC-JIT.md": f"37-Study/14-Runtime-CLR-JIT{M}dnb.md",
    "DotNetBook/23-Study/02-BCL-Essentials.md": "37-Study/31-BCL-Essentials.md",
    "DotNetBook/23-Study/03-Hosting-DI-Config.md": f"37-Study/15-DI-Hosting-Config{M}dnb.md",
    "DotNetBook/23-Study/04-AspNetCore.md": f"37-Study/16-AspNetCore{M}dnb.md",
    "DotNetBook/23-Study/05-EFCore.md": f"37-Study/17-EFCore{M}dnb.md",
    "DotNetBook/23-Study/06-DataAccess-Caching.md": f"37-Study/18-Caching-Resilience-Http{M}dnb-data.md",
    "DotNetBook/23-Study/07-Messaging.md": f"37-Study/20-Observability-Messaging-Background{M}dnb-messaging.md",
    "DotNetBook/23-Study/08-BackgroundProcessing.md": f"37-Study/20-Observability-Messaging-Background{M}dnb-background.md",
    "DotNetBook/23-Study/09-Http-gRPC-SignalR.md": f"37-Study/18-Caching-Resilience-Http{M}dnb-http.md",
    "DotNetBook/23-Study/10-Identity-Security.md": f"37-Study/19-Security-Auth{M}dnb.md",
    "DotNetBook/23-Study/11-Resilience.md": f"37-Study/18-Caching-Resilience-Http{M}dnb-resilience.md",
    "DotNetBook/23-Study/12-Observability.md": f"37-Study/20-Observability-Messaging-Background{M}dnb-observability.md",
    "DotNetBook/23-Study/14-16-ClientSide.md": "37-Study/32-ClientSide.md",
    "DotNetBook/23-Study/17-Testing.md": f"37-Study/28-Testing{M}dnb.md",
    "DotNetBook/23-Study/18-19-Aspire-Deployment.md": f"37-Study/21-Deployment-Perf-Tooling{M}dnb-deploy.md",
    "DotNetBook/23-Study/20-Azure.md": "37-Study/33-Azure.md",
    "DotNetBook/23-Study/21-Performance-Tooling.md": f"37-Study/21-Deployment-Perf-Tooling{M}dnb-perf.md",
    "DotNetBook/23-Study/22-BestPractices-Architecture.md": f"37-Study/22-Architecture-Patterns{M}dnb.md",

    # --- top-level DNB README is kept only as merge input for the new root README
    "DotNetBook/README.md": f"README{M}dnb.md",
}


def git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=ROOT, check=True,
                          capture_output=True, text=True).stdout


def build_mapping() -> dict[str, str]:
    mapping: dict[str, str] = {}
    for f in git("ls-files", "*.md").splitlines():
        if f.startswith(DNB + "/"):
            continue
        parts = f.split("/")
        if len(parts) >= 2 and parts[0] in ROOT_CHAPTERS:
            new = "/".join([ROOT_CHAPTERS[parts[0]], *parts[1:]])
        else:
            new = f  # README.md, GLOSSARY, INDEX, JavaForCSharpDevs/...
        mapping[f] = FILE_MOVES.get(f, new)

    dnb_root = os.path.join(ROOT, DNB)
    for dirpath, dirnames, filenames in os.walk(dnb_root):
        dirnames[:] = [d for d in dirnames if d != ".git"]
        for fn in filenames:
            if not fn.endswith(".md"):
                continue
            rel = os.path.relpath(os.path.join(dirpath, fn), ROOT).replace("\\", "/")
            parts = rel.split("/")
            if rel in FILE_MOVES:
                mapping[rel] = FILE_MOVES[rel]
                continue
            if len(parts) < 3 or parts[1] not in DNB_CHAPTERS:
                raise SystemExit(f"unmapped DNB file: {rel}")
            mapping[rel] = "/".join([DNB_CHAPTERS[parts[1]], *parts[2:]])

    # Collisions: a DNB README/Questions/Coding landing on an existing root one
    # becomes a __MERGE file automatically.
    seen: dict[str, str] = {}
    for old in sorted(mapping, key=lambda k: k.startswith(DNB)):  # root first
        new = mapping[old]
        if new in seen:
            if not old.startswith(DNB):
                raise SystemExit(f"root collision: {old} vs {seen[new]} -> {new}")
            stem, ext = os.path.splitext(new)
            tag = "dnb-" + old.split("/")[1].split("-", 1)[1].lower()
            new = f"{stem}{M}{tag}{ext}"
            if new in seen:
                raise SystemExit(f"double collision {old} -> {new}")
            mapping[old] = new
        seen[new] = old
    return mapping


def link_target(new_path: str) -> str:
    """Where links to a file should point after the merge is complete."""
    if M not in new_path:
        return new_path
    d, fn = os.path.split(new_path)
    if fn.startswith("_"):
        return f"{d}/README.md" if d else "README.md"
    base = fn.split(M)[0] + ".md"
    return f"{d}/{base}" if d else base


LINK_RE = re.compile(r"(\]\()([^)\s]+)(\))")
BACKTICK_DNB_RE = re.compile(r"`DotNetBook/([^`]+)`")


def resolve(old_file: str, href: str, mapping: dict[str, str]) -> str | None:
    """Return the OLD path the link points to, or None if not a local md link."""
    if re.match(r"^[a-z]+:", href) or href.startswith("#") or href.startswith("/"):
        return None
    path = href.split("#")[0]
    if not path:
        return None
    base = P(old_file).parent
    target = os.path.normpath(str(base / path)).replace("\\", "/")
    # DotNetBook links of the form ../../CSharpBook/X  ->  X
    for pre in ("../CSharpBook/", "CSharpBook/"):
        if target.startswith(pre):
            target = target[len(pre):]
    if target.endswith("/") or not target.endswith(".md"):
        cand = target.rstrip("/") + "/README.md"
        if cand in mapping:
            target = cand
    if target in mapping:
        return target
    # DNB file linking a root-book chapter as if it were a sibling
    if old_file.startswith(DNB + "/") and target.startswith(DNB + "/"):
        alt = target[len(DNB) + 1:]
        if alt in mapping:
            return alt
    return "?" + target


# Known-bad links in the original books, fixed by hand here.
MANUAL_LINKS = {
    ("09-MemoryPerformance/02-GarbageCollection.md", "../../DotNetBook/19-Performance/README.md"): "DotNetBook/21-Performance/README.md",
    ("09-MemoryPerformance/03-IDisposable.md", "../../DotNetBook/14-InteropAOT/02-SafeHandle.md"): "14-InteropAOT/02-SafeHandle.md",
    ("02-OOP/Coding.md", "../../01-MustMaster/09-EqualsHashCode.md"): "17-BestPractices/14-Equality.md",
    ("08-Concurrency/02-AsyncAwaitFundamentals.md", "../../DotNetBook/03-HostingAndDI/README.md"): "DotNetBook/03-HostingAndDI/README.md",
}


def rel(from_new: str, to_new: str) -> str:
    r = os.path.relpath(to_new, os.path.dirname(from_new) or ".").replace("\\", "/")
    return r


def main() -> None:
    mapping = build_mapping()
    unresolved: list[str] = []
    new_contents: dict[str, str] = {}

    for old, new in mapping.items():
        with open(os.path.join(ROOT, old), encoding="utf-8", newline="") as fh:
            text = fh.read()

        def fix(m: re.Match[str]) -> str:
            href = m.group(2)
            key = (old, href)
            tgt_old = MANUAL_LINKS.get(key) or resolve(old, href, mapping)
            if tgt_old is None:
                return m.group(0)
            if tgt_old.startswith("?"):
                unresolved.append(f"{old}: {href}")
                return m.group(0)
            anchor = "#" + href.split("#", 1)[1] if "#" in href else ""
            dest = link_target(mapping[tgt_old])
            return f"{m.group(1)}{rel(new, dest)}{anchor}{m.group(3)}"

        text = LINK_RE.sub(fix, text)

        def fix_backtick(m: re.Match[str]) -> str:
            p = "DotNetBook/" + m.group(1)
            cand = p.rstrip("/") + ("/README.md" if not p.endswith(".md") else "")
            if cand not in mapping:
                unresolved.append(f"{old}: `{p}`")
                return m.group(0)
            dest = link_target(mapping[cand])
            label = os.path.dirname(dest) if cand.endswith("README.md") else dest
            return f"[`{label}`]({rel(new, dest)})"

        text = BACKTICK_DNB_RE.sub(fix_backtick, text)
        new_contents[new] = text

    print(f"files: {len(mapping)}  merge-files: {sum(M in n for n in mapping.values())}")
    if unresolved:
        print("UNRESOLVED LINKS:")
        print("\n".join("  " + u for u in unresolved))

    if DRY:
        with open(os.path.join(ROOT, "scripts", "mapping.tsv"), "w", encoding="utf-8") as fh:
            for o, n in sorted(mapping.items(), key=lambda kv: kv[1]):
                fh.write(f"{o}\t{n}\n")
        print("dry run: wrote scripts/mapping.tsv")
        return

    # 1) git mv root files (preserves history), 2) copy DNB files.
    for old, new in mapping.items():
        if old == new:
            continue
        os.makedirs(os.path.join(ROOT, os.path.dirname(new) or "."), exist_ok=True)
        if old.startswith(DNB + "/"):
            shutil.copyfile(os.path.join(ROOT, old), os.path.join(ROOT, new))
        else:
            git("mv", old, new)
    # 3) write rewritten contents
    for new, text in new_contents.items():
        with open(os.path.join(ROOT, new), "w", encoding="utf-8", newline="") as fh:
            fh.write(text)
    with open(os.path.join(ROOT, "scripts", "mapping.tsv"), "w", encoding="utf-8") as fh:
        for o, n in sorted(mapping.items(), key=lambda kv: kv[1]):
            fh.write(f"{o}\t{n}\n")
    # remove now-empty old root chapter folders
    for d in ROOT_CHAPTERS:
        full = os.path.join(ROOT, d)
        if os.path.isdir(full) and not os.listdir(full):
            os.rmdir(full)
    print("done")


if __name__ == "__main__":
    main()
