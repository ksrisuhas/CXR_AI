using System;
using System.Collections.Generic;
using System.IO;
using System.Text;
using UnityEditor;
using UnityEngine;
using UnityEngine.Networking;

public class KnowledgeSearchWindow : EditorWindow
{
    private string searchQuery = "";
    private Vector2 resultsScrollPosition;
    private List<Entry> searchResults = new List<Entry>();
    private List<SourceCitation> searchSources = new List<SourceCitation>();
    private string ragQuestion = "";
    private string ragAnswer = "";
    // COLLAPSIBLE STATE
    private Dictionary<int, bool> expandedEntries =
        new Dictionary<int, bool>();
    private int currentlyEditingID = -1;

    // FILTER SYSTEM
    private int filterIndex = 0;
    private string filterValue = "";
    private int scopeIndex = 0;
    private readonly string[] scopes = { "All sources", "Structured knowledge", "Documents" };
    private readonly string[] scopeValues = { "all", "structured", "documents" };
    private readonly string[] filterValues = { "", "title", "category", "tags", "problem", "solution" };
    private readonly string[] sortValues = { "relevance", "newest", "oldest", "title" };

    private string[] filters =
    {
        "All",
        "Title",
        "Category",
        "Tags",
        "Problem",
        "Solution"
    };
    private int sortIndex = 0;

    private string[] sortOptions =
    {
    "Relevance",
    "Highest ID",
    "Lowest ID",
    "Title"
    };
    private string filePath;
    private Vector2 mainScrollPosition;
    private GUIStyle richLabelStyle;
    private GUIStyle windowTitleStyle;
    private GUIStyle sectionHeadingStyle;
    private GUIStyle labelStyle;
    private GUIStyle bodyStyle;
    private GUIStyle wrappedBodyStyle;
    private GUIStyle textAreaStyle;
    private GUIStyle sourceHeadingStyle;
    private GUIStyle excerptStyle;
    private GUIStyle searchFieldStyle;
    private GUIStyle popupStyle;
    private GUIStyle buttonStyle;
    private bool isSearching = false;
    private string backendStatus = "Connected";
    private string backendErrorMessage = "";
    private string lastSynced = "Never";
    private string documentSearchStatus = "available";
    [MenuItem("Tools/Knowledge Search")]
    public static void ShowWindow()
    {
        var window =
            GetWindow<KnowledgeSearchWindow>(
                "Knowledge Search"
            );

        window.minSize =
            new Vector2(700, 700);
    }

    private void OnEnable()
    {
        filePath = Path.Combine(
            Application.dataPath,
            "knowledge.json"
        );
    }

    private void EnsureStyles()
    {
        if (richLabelStyle != null)
            return;

        windowTitleStyle = new GUIStyle(EditorStyles.boldLabel)
        {
            fontSize = 20
        };
        sectionHeadingStyle = new GUIStyle(EditorStyles.boldLabel)
        {
            fontSize = 18
        };
        labelStyle = new GUIStyle(EditorStyles.label)
        {
            fontSize = 15
        };
        bodyStyle = new GUIStyle(EditorStyles.label)
        {
            fontSize = 16
        };
        wrappedBodyStyle = new GUIStyle(EditorStyles.wordWrappedLabel)
        {
            fontSize = 16,
            wordWrap = true
        };
        sourceHeadingStyle = new GUIStyle(EditorStyles.boldLabel)
        {
            fontSize = 16,
            wordWrap = true
        };
        excerptStyle = new GUIStyle(EditorStyles.wordWrappedLabel)
        {
            fontSize = 15,
            wordWrap = true
        };
        searchFieldStyle = new GUIStyle(EditorStyles.textField)
        {
            fontSize = 16
        };
        textAreaStyle = new GUIStyle(EditorStyles.textArea)
        {
            fontSize = 16,
            wordWrap = true
        };
        popupStyle = new GUIStyle(EditorStyles.popup)
        {
            fontSize = 15
        };
        buttonStyle = new GUIStyle(GUI.skin.button)
        {
            fontSize = 15
        };
        richLabelStyle = new GUIStyle(EditorStyles.wordWrappedLabel)
        {
            richText = true,
            wordWrap = true,
            fontSize = 16
        };
    }

    private void OnGUI()
    {
        EnsureStyles();

        mainScrollPosition =
            EditorGUILayout.BeginScrollView(
                mainScrollPosition
            );
        GUILayout.Space(10);
        GUILayout.Label(
            "Knowledge Search",
            windowTitleStyle
        );

        GUILayout.Space(10);

        // SEARCH FIELD
        GUILayout.Label(
            "Search",
            sectionHeadingStyle
        );

        searchQuery = EditorGUILayout.TextField(
            searchQuery,
            searchFieldStyle,
            GUILayout.Height(38),
            GUILayout.ExpandWidth(true)
        );
        GUILayout.Space(10);

        GUILayout.Box(
            "",
            GUILayout.ExpandWidth(true),
            GUILayout.Height(1)
        );

        GUILayout.Space(5);
        GUILayout.Space(10);


        GUILayout.Space(10);

        if (isSearching)
        {
            EditorGUILayout.HelpBox(
                "Searching Backend...",
                MessageType.Info
            );
        }
        GUILayout.BeginHorizontal("box");

        GUILayout.Label(
            $"Backend: {backendStatus}",
            bodyStyle,
            GUILayout.Width(180)
        );

        GUILayout.FlexibleSpace();

        GUILayout.Label(
            $"Last Sync: {lastSynced}",
            bodyStyle
        );

        GUILayout.EndHorizontal();
        GUILayout.Space(5);

        GUILayout.Box(
            "",
            GUILayout.ExpandWidth(true),
            GUILayout.Height(1)
        );

        GUILayout.Space(5);
        if (!string.IsNullOrEmpty(
            backendErrorMessage))
        {
            EditorGUILayout.HelpBox(
                backendErrorMessage,
                MessageType.Error
            );
        }
        if (documentSearchStatus == "schema_migration_required")
        {
            EditorGUILayout.HelpBox(
                "Document retrieval is disabled until the approved document registry migration is applied. Structured knowledge search remains available.",
                MessageType.Info
            );
        }
        GUILayout.BeginHorizontal("box");

        GUILayout.BeginVertical();
        GUILayout.Label("Sources", labelStyle);
        scopeIndex = EditorGUILayout.Popup(scopeIndex, scopes, popupStyle);
        GUILayout.EndVertical();

        GUILayout.Space(20);

        GUILayout.BeginVertical();
        GUILayout.Label("Structured field", labelStyle);
        EditorGUI.BeginDisabledGroup(scopeIndex == 2);
        filterIndex =
            EditorGUILayout.Popup(
                filterIndex,
                filters,
                popupStyle
            );
        EditorGUI.EndDisabledGroup();
        GUILayout.EndVertical();

        GUILayout.Space(20);

        GUILayout.BeginVertical();
        GUILayout.Label("Sort", labelStyle);
        sortIndex =
            EditorGUILayout.Popup(
                sortIndex,
                sortOptions,
                popupStyle
            );
        GUILayout.EndVertical();

        GUILayout.EndHorizontal();
        if (filterIndex > 0 && scopeIndex != 2)
        {
            filterValue = EditorGUILayout.TextField("Contains", filterValue, searchFieldStyle);
        }
        GUILayout.Space(5);

        GUILayout.Box(
            "",
            GUILayout.ExpandWidth(true),
            GUILayout.Height(1)
        );

        GUILayout.Space(5);
        GUILayout.Space(10);

        // =========================
        // BUTTONS
        // =========================
        GUILayout.BeginHorizontal(
            GUILayout.ExpandWidth(true)
        );
        GUILayout.Space(5);
        EditorGUI.BeginDisabledGroup(isSearching);
        if (GUILayout.Button(
            "Search",
            buttonStyle,
            GUILayout.Height(35),
            GUILayout.ExpandWidth(true)
        ))
        {
            SearchKnowledge();
        }
        EditorGUI.EndDisabledGroup();
        GUILayout.Space(5);
        if (GUILayout.Button(
            "Clear",
            buttonStyle,
            GUILayout.Height(35),
            GUILayout.ExpandWidth(true)
        ))
        {
            searchQuery = "";
            filterValue = "";
            filterIndex = 0;
            scopeIndex = 0;
            sortIndex = 0;
            searchResults.Clear();
            backendErrorMessage = "";
            backendStatus = "Connected";
            ragQuestion = "";
            ragAnswer = "";
            searchSources.Clear();
        }

        GUILayout.EndHorizontal();

        

        GUILayout.Space(10);

        GUILayout.BeginHorizontal(
            GUILayout.ExpandWidth(true)
        );

        if (GUILayout.Button(
            "Export TXT",
            buttonStyle,
            GUILayout.Height(30),
            GUILayout.ExpandWidth(true)
        ))
        {
            ExportResults();
        }

        if (GUILayout.Button(
            "Export CSV",
            buttonStyle,
            GUILayout.Height(30),
            GUILayout.ExpandWidth(true)
        ))
        {
            ExportCSV();
        }

        GUILayout.EndHorizontal();


        // =========================
        // RESULT COUNT
        // =========================
        GUILayout.Space(10);

        GUILayout.Box(
            "",
            GUILayout.ExpandWidth(true),
            GUILayout.Height(1)
        );

        GUILayout.Space(10);

        GUILayout.Label(
            $"Knowledge Results ({searchResults.Count})",
            sectionHeadingStyle
        );
        GUILayout.Space(5);

        GUILayout.Box(
            "",
            GUILayout.ExpandWidth(true),
            GUILayout.Height(1)
        );

        GUILayout.Space(5);

        // =========================    
        // RAG ANSWER SECTION
        // =========================
        if (!string.IsNullOrEmpty(ragAnswer))
        {
            GUILayout.Space(10);

            GUILayout.Label(
                "RAG Response",
                sectionHeadingStyle
            );

            GUILayout.BeginVertical("box");

            GUILayout.Label(
                $"Question: {ragQuestion}",
                sectionHeadingStyle
            );

            GUILayout.Space(5);

            GUILayout.Label(
                ragAnswer,
                wrappedBodyStyle
            );

            if (searchSources.Count > 0)
            {
                GUILayout.Space(8);
                GUILayout.Label("Sources", sectionHeadingStyle);
                foreach (var source in searchSources)
                {
                    string location = source.source_type == "document"
                        ? (source.file_name ?? source.title) + (source.page_number > 0 ? " · page " + source.page_number : "")
                        : "Structured knowledge · " + source.title;
                    GUILayout.Label("[S" + source.rank + "] " + location, sourceHeadingStyle);
                    if (!string.IsNullOrEmpty(source.excerpt))
                        GUILayout.Label(source.excerpt, excerptStyle);
                }
            }

            GUILayout.EndVertical();

            GUILayout.Space(10);
        }

        GUILayout.Space(5);

        // =========================
        // RESULTS SECTION
        // =========================

        if (searchResults.Count > 0)
        {
            GUILayout.Space(5);

            GUILayout.Label(
                "Most Relevant Results",
                sectionHeadingStyle
            );

            GUILayout.Box(
                "",
                GUILayout.ExpandWidth(true),
                GUILayout.Height(1)
            );

            GUILayout.Space(5);
        }

        GUILayout.BeginVertical(
            "box",
            GUILayout.ExpandWidth(true)
        );

        if (searchResults.Count == 0)
        {
            EditorGUILayout.HelpBox(
                searchSources.Count > 0
                    ? "No structured entries matched. Document or source evidence is listed above."
                    : "No matching knowledge entries found.",
                MessageType.Info
            );
        }
        else
        {
            resultsScrollPosition =
                EditorGUILayout.BeginScrollView(
                    resultsScrollPosition,
                    GUILayout.Height(400)
                );

            // Iterate over a snapshot because an asynchronous delete can
            // update searchResults while this GUI is being drawn.
            foreach (var entry in searchResults.ToArray())
            {
                DrawEntry(entry);
            }

            EditorGUILayout.EndScrollView();
        }
        GUILayout.EndVertical();
        EditorGUILayout.EndScrollView();
    }
        void GenerateSearchRequestPayload()
    {
        SearchRequest request =
            new SearchRequest();

        request.query =
            searchQuery;

        request.filter =
            filters[filterIndex];

        request.sort =
            sortOptions[sortIndex];
        request.source_scope = scopeValues[scopeIndex];
        request.filter_field = scopeIndex == 2 ? "" : filterValues[filterIndex];
        request.filter_value = filterValue;
        request.result_sort = sortValues[sortIndex];

        //request.timestamp =
        //    System.DateTime.Now.ToString(
        //        "yyyy-MM-dd HH:mm:ss"
        //    );

        string json =
            JsonUtility.ToJson(
                request,
                true
            );

    }

    async void SendSearchRequestToBackend()
    {
        isSearching = true;
        backendErrorMessage = "";
        Repaint();
        SearchRequest request =
            new SearchRequest();

        request.query = searchQuery;

        request.filter =
            filters[filterIndex];

        request.sort =
            sortOptions[sortIndex];
        request.source_scope = scopeValues[scopeIndex];
        request.filter_field = scopeIndex == 2 ? "" : filterValues[filterIndex];
        request.filter_value = filterValue;
        request.result_sort = sortValues[sortIndex];

        //request.timestamp =
        //    System.DateTime.Now.ToString(
        //        "yyyy-MM-dd HH:mm:ss"
        //    );

        string json =
            JsonUtility.ToJson(
                request,
                true
            );


        byte[] bodyRaw =
            Encoding.UTF8.GetBytes(json);

        UnityWebRequest webRequest =
            new UnityWebRequest(
                "http://127.0.0.1:8000/search",
                "POST"
            );

        webRequest.uploadHandler =
            new UploadHandlerRaw(bodyRaw);

        webRequest.downloadHandler =
            new DownloadHandlerBuffer();

        webRequest.SetRequestHeader(
            "Content-Type",
            "application/json"
        );

        // The first semantic search can initialize the embedding model. Give
        // that cold start enough time to finish before Unity cancels the request.
        webRequest.timeout = 600;
        try
        {
        var operation = webRequest.SendWebRequest();
        while (!operation.isDone) await System.Threading.Tasks.Task.Yield();

        if (webRequest.result ==
            UnityWebRequest.Result.Success)
        {
            string responseJson =
                webRequest.downloadHandler.text;

            SearchResponse parsedResponse =
                JsonUtility.FromJson<SearchResponse>(
                    responseJson
            );

            if (parsedResponse != null &&
    parsedResponse.results != null)
            {
                searchResults.Clear();

                foreach (var result in parsedResponse.results)
                {
                    searchResults.Add(result);
                }

                searchSources = parsedResponse.sources ?? new List<SourceCitation>();
                documentSearchStatus = string.IsNullOrEmpty(parsedResponse.document_search_status)
                    ? "available"
                    : parsedResponse.document_search_status;

                if (parsedResponse.rag_response != null)
                {
                    ragQuestion =
                        parsedResponse.rag_response.question;

                    ragAnswer =
                        parsedResponse.rag_response.answer;
                }
                backendStatus = "Connected";

                lastSynced = DateTime.Now.ToString("HH:mm:ss");
                Repaint();

                Debug.Log(
                    $"Backend Returned: {searchResults.Count} result(s)"
                );
            }


        }
        else
        {
            string requestError = webRequest.error ?? "";
            bool timedOut = requestError.IndexOf(
                "timeout",
                StringComparison.OrdinalIgnoreCase
            ) >= 0 || requestError.IndexOf(
                "timed out",
                StringComparison.OrdinalIgnoreCase
            ) >= 0;

            Debug.LogError(
                "BACKEND ERROR:\n" +
                "Status Code: " +
                webRequest.responseCode +
                "\nResponse:\n" +
                webRequest.downloadHandler.text
            );
            backendStatus = timedOut ? "Warming up" : "Offline";
            backendErrorMessage = timedOut
                ? "The first search is taking longer while the local model warms up. Wait for it to finish, then try Search again."
                : "Search failed. Check the API, database migration status, and local Ollama service.";
        }
        }
        catch (Exception exception)
        {
            bool timedOut = exception.Message.IndexOf(
                "timeout",
                StringComparison.OrdinalIgnoreCase
            ) >= 0 || exception.Message.IndexOf(
                "timed out",
                StringComparison.OrdinalIgnoreCase
            ) >= 0;
            backendStatus = timedOut ? "Warming up" : "Offline";
            backendErrorMessage = timedOut
                ? "The first search is taking longer while the local model warms up. Wait for it to finish, then try Search again."
                : "Search failed: " + exception.GetType().Name;
            Debug.LogError("Knowledge search failed: " + exception.GetType().Name);
        }
        finally
        {
            webRequest.Dispose();
            isSearching = false;
            Repaint();
        }
    }
    // =========================================
    // SEARCH LOGIC
    // =========================================
    void SearchKnowledge()
    {
        if (isSearching)
        {
            return;
        }
        searchResults.Clear();
        searchSources.Clear();
        ragAnswer = "";
        documentSearchStatus = "available";
        if (string.IsNullOrWhiteSpace(searchQuery) || searchQuery.Trim().Length < 5)
        {
            backendErrorMessage = "Enter a search question with at least 5 characters.";
            Repaint();
            return;
        }
        if (scopeIndex != 2 && filterIndex > 0 && string.IsNullOrWhiteSpace(filterValue))
        {
            backendErrorMessage = "Enter text for the structured field filter.";
            Repaint();
            return;
        }

        SendSearchRequestToBackend();
    }

    // =========================================
    // DRAW ENTRY
    // =========================================
    void DrawEntry(Entry entry)
    {
        GUILayout.BeginVertical("box");

        // INITIALIZE STATE
        if (!expandedEntries.ContainsKey(entry.id))
        {
            expandedEntries[entry.id] = false;
        }

        bool expanded =
            expandedEntries[entry.id];

        // HEADER
        string arrow =
            expanded ? "▼" : "▶";

        GUIStyle headerStyle =
            new GUIStyle(sectionHeadingStyle);

        headerStyle.richText = true;

        if (GUILayout.Button(
            $"{arrow} {HighlightMatch(entry.title)}",
            headerStyle
        ))
        {
            expandedEntries[entry.id] =
                !expanded;
        }

        // EXPANDED CONTENT
        if (expandedEntries[entry.id])
        {
            bool isEditing =
                currentlyEditingID == entry.id;

            GUILayout.Space(5);

            // =====================================
            // EDIT MODE
            // =====================================
            if (isEditing)
            {
                GUILayout.Label("Title", labelStyle);
                entry.title = EditorGUILayout.TextField(
                    entry.title,
                    searchFieldStyle
                );

                GUILayout.Label("Category", labelStyle);
                entry.category = EditorGUILayout.TextField(
                    entry.category,
                    searchFieldStyle
                );

                GUILayout.Label("Tags", labelStyle);

                string tagsString =
                    string.Join(",", entry.tags);

                tagsString =
                    EditorGUILayout.TextField(tagsString, searchFieldStyle);

                entry.tags =
                    new List<string>(
                        tagsString.Split(',')
                    );

                // DYNAMIC HEIGHTS
                float problemHeight =
                    Mathf.Max(
                        60,
                        textAreaStyle.CalcHeight(
                            new GUIContent(entry.problem),
                            position.width - 40
                        )
                    );

                float solutionHeight =
                    Mathf.Max(
                        60,
                        textAreaStyle.CalcHeight(
                            new GUIContent(entry.solution),
                            position.width - 40
                        )
                    );

                // PROBLEM FIELD
                GUILayout.Label("Problem", labelStyle);

                entry.problem =
                    EditorGUILayout.TextArea(
                        entry.problem,
                        textAreaStyle,
                        GUILayout.Height(problemHeight)
                    );

                // SOLUTION FIELD
                GUILayout.Label("Solution", labelStyle);

                entry.solution =
                    EditorGUILayout.TextArea(
                        entry.solution,
                        textAreaStyle,
                        GUILayout.Height(solutionHeight)
                    );  
            }

            // =====================================
            // NORMAL VIEW MODE
            // =====================================
            else
            {
                GUILayout.Label(
                    $"Category: {HighlightMatch(entry.category)}",
                    richLabelStyle
                );

                // TAGS LABEL
                GUILayout.Label("Tags", labelStyle);

                // SPLIT TAGS
                List<string> splitTags =
                    entry.tags;

                // TAG BUTTON ROW
                GUILayout.BeginHorizontal();

                foreach (string rawTag in splitTags)
                {
                    string tag = rawTag.Trim();

                    if (GUILayout.Button(
                        HighlightMatch(tag),
                        richLabelStyle,
                        GUILayout.Height(32)
                    ))
                    {
                        searchQuery = "Find entries tagged " + tag;

                        // TAG FILTER INDEX
                        filterIndex = 3;
                        filterValue = tag;
                        scopeIndex = 1;

                        SearchKnowledge();

                        Debug.Log(
                            $"Quick Filter Tag: {tag}"
                        );
                    }
                }

                GUILayout.EndHorizontal();

                GUILayout.Label(
                    $"Problem: {HighlightMatch(entry.problem)}",
                    richLabelStyle
                );

                GUILayout.Label(
                    $"Solution: {HighlightMatch(entry.solution)}",
                    richLabelStyle
                );
            }

            GUILayout.Label(
                $"Created: {entry.createdAt}",
                labelStyle
            );
            

            GUILayout.Space(10);

            // =====================================
            // ACTION BUTTONS
            // =====================================
            GUILayout.BeginHorizontal();

            // =========================
            // EDIT BUTTON
            // =========================
            if (!isEditing)
            {
                if (GUILayout.Button("Edit", buttonStyle))
                {
                    currentlyEditingID = entry.id;

                    Debug.Log(
                        $"Editing Mode Enabled: {entry.id}"
                    );
                }
            }

            // =========================
            // SAVE BUTTON
            // =========================
            if (isEditing)
            {
                if (GUILayout.Button("Save Changes", buttonStyle))
                {
                    SaveEditedEntry(entry);

                    currentlyEditingID = -1;

                    Debug.Log(
                        $"Saved Changes: {entry.id}"
                    );
                }
            }
            
            // =========================
            // DELETE BUTTON
            // =========================
            if (GUILayout.Button("Delete", buttonStyle))
            {
                DeleteEntry(entry.id);
            }

            GUILayout.EndHorizontal();
        }

        GUILayout.EndVertical();
        GUILayout.Space(8);
    }

    async void DeleteEntry(int entryID)
    {
        bool confirm = EditorUtility.DisplayDialog(
            "Delete Knowledge Entry",
            $"Are you sure you want to delete entry {entryID}?",
            "Delete",
            "Cancel"
        );

        if (!confirm)
        {
            return;
        }

        string url =
            $"http://127.0.0.1:8000/query/{entryID}";

        // Ask the backend to delete the database record first.
        using (UnityWebRequest webRequest = UnityWebRequest.Delete(url))
        {
            webRequest.downloadHandler =
                new DownloadHandlerBuffer();

            try
            {
                var operation = webRequest.SendWebRequest();

                while (!operation.isDone)
                {
                    await System.Threading.Tasks.Task.Yield();
                }

                if (webRequest.result != UnityWebRequest.Result.Success)
                {
                    Debug.LogError(
                        "DELETE FAILED:\n" +
                        "Status Code: " + webRequest.responseCode +
                        "\nResponse: " +
                        webRequest.downloadHandler.text
                    );

                    backendStatus = "Offline";
                    backendErrorMessage =
                        "Unable to delete entry from backend. The entry remains in the results.";

                    Repaint();
                    return;
                }
            }
            catch (Exception ex)
            {
                Debug.LogError(
                    "DELETE REQUEST ERROR: " + ex.Message
                );

                backendStatus = "Offline";
                backendErrorMessage =
                    "An error occurred while deleting the entry from the backend.";

                Repaint();
                return;
            }
        }

        // The backend confirmed deletion. Update the local JSON copy if it exists.
        if (File.Exists(filePath))
        {
            try
            {
                string json = File.ReadAllText(filePath);

                Wrapper data =
                    JsonUtility.FromJson<Wrapper>(json);

                if (data != null && data.entries != null)
                {
                    data.entries.RemoveAll(
                        entry => entry.id == entryID
                    );

                    string updatedJson =
                        JsonUtility.ToJson(data, true);

                    File.WriteAllText(filePath, updatedJson);
                    AssetDatabase.Refresh();
                }
                else
                {
                    Debug.LogWarning(
                        "Backend deletion succeeded, but local knowledge.json " +
                        "does not contain a valid entries list."
                    );
                }
            }
            catch (Exception ex)
            {
                // Do not report the backend deletion as failed because the
                // database record has already been deleted successfully.
                Debug.LogWarning(
                    "Backend deletion succeeded, but local knowledge.json " +
                    "could not be updated: " + ex.Message
                );
            }
        }
        else
        {
            Debug.LogWarning(
                "Backend deletion succeeded. Local knowledge.json was not found; " +
                "the local file was left unchanged."
            );
        }

        // Update the UI only after the backend confirms the deletion.
        searchResults.RemoveAll(
            entry => entry.id == entryID
        );

        expandedEntries.Remove(entryID);

        if (currentlyEditingID == entryID)
        {
            currentlyEditingID = -1;
        }

        backendStatus = "Connected";
        backendErrorMessage = "";

        Debug.Log(
            $"Successfully deleted Entry: {entryID} from the backend."
        );

        Repaint();
    }
    void SaveEditedEntry(Entry updatedEntry)
    {
        if (!File.Exists(filePath))
        {
            Debug.LogError(
                "knowledge.json not found"
            );
            return;
        }

        string json =
            File.ReadAllText(filePath);

        Wrapper data =
            JsonUtility.FromJson<Wrapper>(json);

        if (data == null ||
            data.entries == null)
        {
            Debug.LogError(
                "No entries found"
            );
            return;
        }

        // FIND ENTRY
        for (int i = 0; i < data.entries.Count; i++)
        {
            if (data.entries[i].id ==
                updatedEntry.id)
            {
                data.entries[i] = updatedEntry;
                break;
            }
        }

        // SAVE UPDATED JSON
        string updatedJson =
            JsonUtility.ToJson(data, true);

        File.WriteAllText(
            filePath,
            updatedJson
        );

        AssetDatabase.Refresh();
    }
    string HighlightMatch(string text)
    {
        if (string.IsNullOrEmpty(searchQuery))
        {
            return text;
        }

        if (string.IsNullOrEmpty(text))
        {
            return text;
        }

        string highlightedText = text;

        string lowerText =
            text.ToLower();

        string lowerQuery =
            searchQuery.ToLower();

        int startIndex = 0;

        while (true)
        {
            int matchIndex =
                lowerText.IndexOf(
                    lowerQuery,
                    startIndex
                );

            if (matchIndex < 0)
            {
                break;
            }

            string originalMatch =
                highlightedText.Substring(
                    matchIndex,
                    searchQuery.Length
                );

            string highlightedMatch =
                $"<color=yellow><b>{originalMatch}</b></color>";

            highlightedText =
                highlightedText.Remove(
                    matchIndex,
                    searchQuery.Length
                );

            highlightedText =
                highlightedText.Insert(
                    matchIndex,
                    highlightedMatch
                );

            // UPDATE LOWER TEXT
            lowerText =
                highlightedText.ToLower();

            startIndex =
                matchIndex +
                highlightedMatch.Length;
        }

        return highlightedText;
    }
    void ExportResults()
    {
        if (searchResults.Count == 0 && searchSources.Count == 0)
        {
            Debug.Log("No search results to export");
            return;
        }

        List<string> lines =
            new List<string>();

        foreach (var entry in searchResults)
        {
            lines.Add(
                "=================================="
            );
            lines.Add($"Title: {entry.title}");

            lines.Add($"Category: {entry.category}");

            lines.Add($"Tags: {string.Join(",", entry.tags)}");

            lines.Add($"Problem: {entry.problem}");

            lines.Add($"Solution: {entry.solution}");

            

            lines.Add(
                $"Created: {entry.createdAt}"
            );

            lines.Add("");
        }

        foreach (var source in searchSources)
        {
            string location = source.source_type == "document"
                ? (source.file_name ?? source.title) + (source.page_number > 0 ? " page " + source.page_number : "")
                : "Structured knowledge · " + source.title;
            lines.Add("Source [S" + source.rank + "]: " + location);
            lines.Add(source.excerpt ?? "");
            lines.Add("");
        }

        SaveExport(lines, "txt");
    }

    void SaveExport(List<string> lines, string extension)
    {
        string exportPath = EditorUtility.SaveFilePanel(
            "Export knowledge", Environment.GetFolderPath(Environment.SpecialFolder.MyDocuments),
            "knowledge_export", extension);
        if (string.IsNullOrEmpty(exportPath))
            return;
        try
        {
            File.WriteAllLines(exportPath, lines);
            Debug.Log("Knowledge export completed.");
        }
        catch (Exception exception)
        {
            EditorUtility.DisplayDialog("Export failed", "Could not write the file. " + exception.GetType().Name, "OK");
        }
    }

    void ExportCSV()
    {
        if (searchResults.Count == 0 && searchSources.Count == 0)
        {
            Debug.Log(
                "No search results to export"
            );

            return;
        }

        List<string> lines =
            new List<string>();

        lines.Add("RowType,Rank,Title,Category,Tags,Problem,Solution,Code,CreatedAt,SourceType,FileName,Page,Excerpt");

        foreach (var entry in searchResults)
        {
            lines.Add(CsvRow("entry", "", entry.title, entry.category,
                string.Join(",", entry.tags ?? new List<string>()), entry.problem,
                entry.solution, entry.codeSnippet, entry.createdAt, "", "", "", ""));
        }

        foreach (var source in searchSources)
        {
            lines.Add(CsvRow("source", source.rank.ToString(), source.title, "", "", "", "", "", "",
                source.source_type, source.file_name,
                source.page_number > 0 ? source.page_number.ToString() : "", source.excerpt));
        }

        SaveExport(lines, "csv");
    }
    string CsvRow(params string[] values)
    {
        return string.Join(",", Array.ConvertAll(values, value => "\"" + Csv(value) + "\""));
    }
    string Csv(string value)
    {
        return (value ?? "").Replace("\"", "\"\"").Replace("\r", " ").Replace("\n", " ");
    }
    // =========================================
    // DATA MODEL
    // =========================================
    [System.Serializable]
    public class Entry
    {
        public int id;

        public string title;

        public string category;

        public List<string> tags;

        public string problem;

        public string solution;

        public string createdAt;
        [System.NonSerialized]
        public int relevanceScore;
        [System.NonSerialized]
        public List<string> matchedFields =
        new List<string>();
        public string codeSnippet;

        public string gen_answer;
    }

    [System.Serializable]
    public class SearchRequest
    {
        public string query;

        public string filter;   

        public string sort;
        public string source_scope;
        public string filter_field;
        public string filter_value;
        public string result_sort;

        //public string timestamp;
    }

    [System.Serializable]
    public class BackendEntryList
    {
        public List<Entry> entries;
    }

    [System.Serializable]
    public class Wrapper
    {
        public List<Entry> entries;
    }
    [System.Serializable]
    public class RAGResponse
    {
        public string question;

        public string answer;
        public string status;
    }
    [System.Serializable]
    public class SearchResponse
    {
        public List<Entry> results;

        public RAGResponse rag_response;

        public List<SourceCitation> sources;
        public string document_search_status;
    }
    [System.Serializable]
    public class SourceCitation
    {
        public string source_id;
        public string source_type;
        public string title;
        public string file_name;
        public int page_number;
        public int chunk_index;
        public string excerpt;
        public float distance;
        public int rank;
    }
}
