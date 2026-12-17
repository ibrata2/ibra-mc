using System.Diagnostics;
using System.Reflection;
using Adawat.Core;

namespace Adawat.App;

/// <summary>
/// Which Windows edition this build is: the original (installer from the website, updates from GitHub) or the
/// Microsoft Store edition (MSIX, updates only through Microsoft Store). Fixed at compile time by the
/// MICROSOFT_STORE constant (msbuild -p:IBMCStore=true); there is no setting that switches it.
/// </summary>
public static class Edition
{
#if MICROSOFT_STORE
    public const bool IsStore = true;
    /// <summary>Different names from the original edition, so the two can be installed side by side without one
    /// answering for the other.</summary>
    public const string InstanceName = "Local\\IbraMC.Store.SingleInstance";
    public const string PipeName = "IbraMC.Store.Open";
#else
    public const bool IsStore = false;
    public const string InstanceName = "Local\\IBMC.SingleInstance";
    public const string PipeName = "IBMC.Open";
#endif

    /// <summary>The Microsoft Store product ID baked in at build time (empty until the Partner Center product exists).</summary>
    public static string StoreId =>
        typeof(Edition).Assembly.GetCustomAttributes<AssemblyMetadataAttribute>().FirstOrDefault(a => a.Key == "IbraMC.StoreId")?.Value ?? "";

    /// <summary>This copy's version: the package version when installed from the Store, else the assembly version.</summary>
    public static string VersionText
    {
        get
        {
#if MICROSOFT_STORE
            try
            {
                var v = global::Windows.ApplicationModel.Package.Current.Id.Version;
                return $"{v.Major}.{v.Minor}.{v.Build}";
            }
            catch (Exception) { }
#endif
            var a = typeof(Edition).Assembly.GetName().Version ?? new Version(0, 0, 0);
            return $"{a.Major}.{a.Minor}.{Math.Max(0, a.Build)}";
        }
    }
}

#if MICROSOFT_STORE
/// <summary>
/// Updates for the Microsoft Store edition, through Microsoft Store only (global::Windows.Services.Store.StoreContext).
/// Nothing here talks to GitHub or the website, downloads an installer or replaces files: the Store downloads and
/// installs the new package. When the Store APIs are unavailable (for example a test install that did not come from the
/// Store) the button opens the app's Store page, or Store "Downloads and updates", and says so honestly.
/// </summary>
public static class StoreUpdates
{
    private static string T(string english, string arabic) => L10n.IsArabic ? arabic : english;

    public static bool IsPackaged
    {
        get
        {
            try { _ = global::Windows.ApplicationModel.Package.Current.Id; return true; }
            catch (Exception) { return false; }
        }
    }

    /// <summary>The Settings button: asks the Store, installs through the Store, or opens the Store.</summary>
    public static async Task CheckNow(System.Windows.Window? owner, Action<string> status)
    {
        status(T("Checking Microsoft Store…", "جاري البحث في Microsoft Store…"));
        if (!IsPackaged)
        {
            OpenStore(status, T("This copy was not installed from Microsoft Store. Opening Microsoft Store…",
                                "هذه النسخة ما منصبة من Microsoft Store. جاري فتح المتجر…"));
            return;
        }
        try
        {
            var context = global::Windows.Services.Store.StoreContext.GetDefault();
            if (owner != null)
            {
                var handle = new System.Windows.Interop.WindowInteropHelper(owner).EnsureHandle();
                WinRT.Interop.InitializeWithWindow.Initialize(context, handle);
            }
            var updates = await context.GetAppAndOptionalStorePackageUpdatesAsync();
            if (updates.Count == 0)
            {
                status(T($"You have the latest version ({Edition.VersionText}).", $"عندك آخر نسخة ({Edition.VersionText})."));
                return;
            }
            status(T("An update is available. Microsoft Store is downloading it…", "يوجد تحديث. Microsoft Store دا ينزله…"));
            var operation = context.RequestDownloadAndInstallStorePackageUpdatesAsync(updates);
            operation.Progress = (_, progress) =>
            {
                var percent = (int)Math.Round(Math.Clamp(progress.TotalDownloadProgress, 0, 1) * 100);
                var text = progress.PackageUpdateState == global::Windows.Services.Store.StorePackageUpdateState.Deploying
                    ? T("Installing the update… Ibra MC may close and reopen.", "جاري تنصيب التحديث… البرنامج ممكن يتسكر ويرجع يفتح.")
                    : T($"Downloading the update… {percent}%", $"جاري تنزيل التحديث… {percent}%");
                owner?.Dispatcher.BeginInvoke(() => status(text));
            };
            var result = await operation;
            status(result.OverallState switch
            {
                global::Windows.Services.Store.StorePackageUpdateState.Completed => T("Update installed.", "تم تنصيب التحديث."),
                global::Windows.Services.Store.StorePackageUpdateState.Canceled => T("Update cancelled.", "تم إلغاء التحديث."),
                _ => T("Microsoft Store could not install the update now. Try again from Microsoft Store.",
                       "Microsoft Store ما گدر ينصب التحديث هسه. جرّب من داخل المتجر."),
            });
        }
        catch (Exception e)
        {
            Log.Write($"store update check: {e.Message}");
            OpenStore(status, T("Couldn't reach Microsoft Store from the app. Opening Microsoft Store…",
                                "ما گدرت أوصل لـ Microsoft Store من البرنامج. جاري فتح المتجر…"));
        }
    }

    /// <summary>The app's own Store page when the product ID is known, else Store "Downloads and updates".</summary>
    private static void OpenStore(Action<string> status, string message)
    {
        var uri = Edition.StoreId.Length > 0 ? $"ms-windows-store://pdp/?ProductId={Edition.StoreId}" : "ms-windows-store://downloadsandupdates";
        try
        {
            Process.Start(new ProcessStartInfo(uri) { UseShellExecute = true });
            status(message);
        }
        catch (Exception)
        {
            status(T("Couldn't open Microsoft Store. Open it and look in Library for updates.",
                     "ما گدرت أفتح Microsoft Store. افتحه وشوف التحديثات من «المكتبة»."));
        }
    }

    /// <summary>QA: asks the Store for updates without any window and writes what happened (no install).</summary>
    public static int Probe(string output)
    {
        string text;
        try
        {
            if (!IsPackaged) text = "not-packaged";
            else
            {
                var updates = global::Windows.Services.Store.StoreContext.GetDefault().GetAppAndOptionalStorePackageUpdatesAsync().AsTask().GetAwaiter().GetResult();
                text = $"store-ok updates={updates.Count}";
            }
        }
        catch (Exception e) { text = $"store-error {e.GetType().Name}: {e.Message}"; }
        File.WriteAllText(output, $"{text}\nversion={Edition.VersionText}\nstoreId={Edition.StoreId}\n");
        return 0;
    }
}
#endif
