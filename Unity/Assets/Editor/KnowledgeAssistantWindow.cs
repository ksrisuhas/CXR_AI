using UnityEngine.Networking;
using System.Text;
using System.Threading.Tasks;
using UnityEditor;
using UnityEngine;
using System.IO;
using System.Collections.Generic;
using System;

public class KnowledgeAssistantWindow : EditorWindow
{
    private string entryTitle = "";
    private string category = "";
    private string tags = "";
    private string problem = "";
    private string solution = "";
    private string codeSnippet = "";
    private string filePath;
    private string pendingPath;
    private Entry pendingEntry;
    private bool pendingReadFailed;
    private const string API_URL = "http://127.0.0.1:8000/query";
    private string saveStatus = "";
    private bool isSending = false;

    [MenuItem("Tools/Knowledge Assistant")]
    public static void ShowWindow()
    {
        GetWindow<KnowledgeAssistantWindow>("Knowledge Assistant");
    }

    private void OnEnable()
    {
        filePath = Path.Combine(Application.dataPath, "knowledge.json");
        pendingPath = Path.Combine(Directory.GetParent(Application.dataPath).FullName,
            "Library", "CXR", "pending_knowledge.json");
        try
        {
            if (File.Exists(pendingPath))
            {
                string json = File.ReadAllText(pendingPath);
                if (!string.IsNullOrWhiteSpace(json))
                    pendingEntry = JsonUtility.FromJson<Entry>(json);
            }
            if (pendingEntry != null)
                saveStatus = "A locally saved entry is waiting for synchronization.";
        }
        catch (Exception exception)
        {
            pendingReadFailed = true;
            saveStatus = "Could not read the pending entry. Review Library/CXR/pending_knowledge.json before saving. " + exception.GetType().Name;
        }
    }

    private void OnGUI()
    {
        GUILayout.Label(
            "AI Knowledge Assistant",
            EditorStyles.boldLabel
        );

        GUILayout.Label(
            "Create and synchronize knowledge entries with the AI backend.",
            EditorStyles.wordWrappedMiniLabel
        );

        if (!string.IsNullOrEmpty(saveStatus))
        {
            EditorGUILayout.HelpBox(saveStatus, isSending ? MessageType.Info : MessageType.None);
        }

        GUILayout.Space(5);

        entryTitle = EditorGUILayout.TextField("Title", entryTitle);

        category = EditorGUILayout.TextField("Category", category);

        tags = EditorGUILayout.TextField("Tags", tags);

        GUILayout.Space(5);

        

        GUILayout.Space(5);

        GUILayout.Label("Problem");
        problem = EditorGUILayout.TextArea(problem, GUILayout.Height(80));

        GUILayout.Space(5);

        GUILayout.Label("Code Snippet");

        codeSnippet =
            EditorGUILayout.TextArea(
                codeSnippet,
                GUILayout.Height(60)
            );

        GUILayout.Label("Solution");
        solution = EditorGUILayout.TextArea(solution, GUILayout.Height(80));

        GUILayout.Space(10);

        GUILayout.Box(
            "",
            GUILayout.ExpandWidth(true),
            GUILayout.Height(1)
        );

        GUILayout.Space(10);

        EditorGUI.BeginDisabledGroup(isSending || pendingEntry != null || pendingReadFailed);
        if (GUILayout.Button(
            "Save Entry",
            GUILayout.Height(40)
        ))
        {
            SaveEntry();
        }
        EditorGUI.EndDisabledGroup();
        if (pendingEntry != null)
        {
            EditorGUI.BeginDisabledGroup(isSending);
            if (GUILayout.Button("Retry pending synchronization"))
                RetryPending();
            EditorGUI.EndDisabledGroup();
        }
    }

    // =========================================
    // SAVE ENTRY
    // =========================================
    void SaveEntry()
    {
        if (isSending || pendingEntry != null || pendingReadFailed)
        {
            saveStatus = "A backend save is already in progress.";
            return;
        }
        if (string.IsNullOrWhiteSpace(entryTitle) || entryTitle.Trim().Length < 5 ||
            string.IsNullOrWhiteSpace(category) || string.IsNullOrWhiteSpace(problem) ||
            problem.Trim().Length < 10 || string.IsNullOrWhiteSpace(solution) ||
            solution.Trim().Length < 20)
        {
            saveStatus = "Enter a category, a title of at least 5 characters, a problem of at least 10 characters, and a solution of at least 20 characters.";
            return;
        }
        List<Entry> entries = new List<Entry>();

        // LOAD EXISTING JSON
        if (File.Exists(filePath))
        {
            string json = File.ReadAllText(filePath);

            Wrapper existingData = JsonUtility.FromJson<Wrapper>(json);

            if (existingData != null && existingData.entries != null)
            {
                entries = existingData.entries;
            }
        }


        // CREATE NEW ENTRY
        Entry newEntry = new Entry()
        {
            title = entryTitle,
            category = category,
            tags = tags,
            problem = problem,
            codeSnippet = codeSnippet,
            solution = solution,
            createdAt = DateTime.Now.ToString("yyyy-MM-dd HH:mm:ss")
        };

        // ADD ENTRY
        entries.Add(newEntry);

        // CREATE WRAPPER
        Wrapper wrapper = new Wrapper();
        wrapper.entries = entries;

        // CONVERT TO JSON
        string newJson = JsonUtility.ToJson(wrapper, true);

        // SAVE FILE
        File.WriteAllText(filePath, newJson);

        pendingEntry = newEntry;
        try
        {
            Directory.CreateDirectory(Path.GetDirectoryName(pendingPath));
            File.WriteAllText(pendingPath, JsonUtility.ToJson(pendingEntry));
        }
        catch (Exception exception)
        {
            saveStatus = "Entry saved locally, but the pending sync record could not be written. " + exception.GetType().Name;
            return;
        }

        // REFRESH UNITY
        AssetDatabase.Refresh();

        Debug.Log(
            "Knowledge Entry Saved Successfully"
        );

        SendEntryToBackend(newEntry);

        // CLEAR FORM
        entryTitle = "";
        category = "";
        tags = "";
        problem = "";
        solution = "";
        codeSnippet = "";
    }

    void ClearPending()
    {
        File.WriteAllText(pendingPath, "");
        pendingEntry = null;
    }

    bool MatchesPending(BackendEntry entry)
    {
        if (pendingEntry == null || entry == null)
            return false;
        bool same(string left, string right) => (left ?? "") == (right ?? "");
        var localTags = new List<string>();
        foreach (string tag in (pendingEntry.tags ?? "").Split(','))
            if (!string.IsNullOrWhiteSpace(tag)) localTags.Add(tag.Trim());
        var remoteTags = new List<string>();
        foreach (string tag in entry.tags ?? new List<string>())
            if (!string.IsNullOrWhiteSpace(tag)) remoteTags.Add(tag.Trim());
        localTags.Sort(StringComparer.OrdinalIgnoreCase);
        remoteTags.Sort(StringComparer.OrdinalIgnoreCase);
        return same(pendingEntry.title, entry.title) && same(pendingEntry.category, entry.category)
            && same(pendingEntry.problem, entry.problem) && same(pendingEntry.solution, entry.solution)
            && same(pendingEntry.codeSnippet, entry.codeSnippet)
            && string.Equals(string.Join(",", localTags), string.Join(",", remoteTags), StringComparison.OrdinalIgnoreCase);
    }

    async void RetryPending()
    {
        if (pendingEntry == null || isSending)
            return;
        isSending = true;
        saveStatus = "Checking whether the backend already saved this entry...";
        bool shouldSend = false;
        using (var request = UnityWebRequest.Get(API_URL))
        {
            request.timeout = 60;
            try
            {
                var operation = request.SendWebRequest();
                while (!operation.isDone) await Task.Yield();
                if (request.result != UnityWebRequest.Result.Success)
                {
                    saveStatus = "Could not check the backend. The pending entry was retained.";
                    return;
                }
                WrapperBackend response = JsonUtility.FromJson<WrapperBackend>("{\"entries\":" + request.downloadHandler.text + "}");
                if (response == null || response.entries == null)
                {
                    saveStatus = "Could not read backend entries. The pending entry was retained.";
                    return;
                }
                foreach (BackendEntry entry in response.entries)
                {
                    if (MatchesPending(entry))
                    {
                        ClearPending();
                        saveStatus = "The backend already contains this entry. Synchronization complete.";
                        return;
                    }
                }
                shouldSend = true;
            }
            catch (Exception exception)
            {
                saveStatus = "Could not check the backend. " + exception.GetType().Name;
            }
            finally
            {
                isSending = false;
                Repaint();
            }
        }
        if (shouldSend && pendingEntry != null)
            SendEntryToBackend(pendingEntry);
    }

    async void SendEntryToBackend(
    Entry entry
)
    {
        BackendEntry backendEntry =
            new BackendEntry();

        backendEntry.title =
            entry.title;

        backendEntry.category =
            entry.category;

        backendEntry.problem =
            entry.problem;

        backendEntry.solution =
            entry.solution;

        backendEntry.codeSnippet =
            entry.codeSnippet;

        backendEntry.tags =
            new List<string>();

        foreach (string tag in (entry.tags ?? "").Split(','))
        {
            if (!string.IsNullOrWhiteSpace(tag))
                backendEntry.tags.Add(tag.Trim());
        }

        string json =
            JsonUtility.ToJson(
                backendEntry,
                true
            );

        byte[] bodyRaw =
            Encoding.UTF8.GetBytes(json);

        UnityWebRequest request =
            new UnityWebRequest(
                API_URL,
                "POST"
            );

        request.uploadHandler =
            new UploadHandlerRaw(bodyRaw);

        request.downloadHandler =
            new DownloadHandlerBuffer();

        request.SetRequestHeader(
            "Content-Type",
            "application/json"
        );
        request.timeout = 60;
        isSending = true;
        saveStatus = "Entry saved locally; synchronizing with backend...";
        Repaint();
        try
        {
            var operation = request.SendWebRequest();
            while (!operation.isDone) await Task.Yield();

            if (request.result == UnityWebRequest.Result.Success)
            {
                ClearPending();
                saveStatus = "Entry saved locally and synchronized with backend.";
                Debug.Log("Backend entry saved successfully.");
            }
            else
            {
                saveStatus = "Entry saved locally, but backend synchronization failed. Retry from this window.";
                Debug.LogError("Backend entry synchronization failed: HTTP " + request.responseCode + " (" + request.result + ").");
            }
        }
        catch (Exception exception)
        {
            saveStatus = "Entry saved locally, but backend synchronization failed. " + exception.GetType().Name;
            Debug.LogError("Backend entry synchronization failed: " + exception.GetType().Name);
        }
        finally
        {
            isSending = false;
            request.Dispose();
            Repaint();
        }
    }

    

    // =========================================
    // ENTRY MODEL
    // =========================================
    [System.Serializable]
    public class Entry
    {
        public string title;

        public string category;

        public string tags;

        public string problem;

        public string solution;

        public string codeSnippet;

        public string createdAt;
    }

    [System.Serializable]
    public class BackendEntry
    {
        public string title;

        public string category;

        public List<string> tags;

        public string problem;

        public string solution;

        public string codeSnippet;
    }

    // =========================================
    // JSON WRAPPER
    // =========================================
    [System.Serializable]
    public class Wrapper
    {
        public List<Entry> entries;
    }

    [System.Serializable]
    public class WrapperBackend
    {
        public List<BackendEntry> entries;
    }
}
