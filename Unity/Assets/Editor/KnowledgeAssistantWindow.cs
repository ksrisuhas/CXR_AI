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

        EditorGUI.BeginDisabledGroup(isSending);
        if (GUILayout.Button(
            "Save Entry",
            GUILayout.Height(40)
        ))
        {
            SaveEntry();
        }
        EditorGUI.EndDisabledGroup();
    }

    // =========================================
    // SAVE ENTRY
    // =========================================
    void SaveEntry()
    {
        if (isSending)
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

        foreach (string tag in entry.tags.Split(','))
        {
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
                saveStatus = "Entry saved locally and synchronized with backend.";
                Debug.Log("Backend entry saved successfully.");
            }
            else
            {
                saveStatus = "Entry saved locally, but backend synchronization failed. Check that the API is running and retry from the search window.";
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
}
