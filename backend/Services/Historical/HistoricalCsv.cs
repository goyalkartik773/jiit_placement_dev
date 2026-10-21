using System.Text;

namespace JIITPlacement.Services.Historical
{
    /// <summary>
    /// Minimal RFC-4180 CSV reader.  The 2025-26 source CSVs quote any field
    /// containing a comma — embedded JSON eligibility arrays, semicolon-joined
    /// role/package lists and student names all rely on it — so a naive
    /// <c>Split(',')</c> would corrupt the data.  No external dependency.
    /// </summary>
    public static class HistoricalCsv
    {
        /// <summary>Read a CSV file into records (first record is the header row).</summary>
        public static List<string[]> ReadFile(string path)
            => Read(File.ReadAllText(path, Encoding.UTF8));

        /// <summary>Parse CSV text into records. Handles quotes, "" escapes,
        /// embedded commas and embedded newlines; tolerates CRLF or LF.</summary>
        public static List<string[]> Read(string text)
        {
            var records = new List<string[]>();
            var fields = new List<string>();
            var sb = new StringBuilder();
            bool inQuotes = false;
            int i = 0, n = text.Length;

            while (i < n)
            {
                char c = text[i];

                if (inQuotes)
                {
                    if (c == '"')
                    {
                        // "" inside a quoted field is a literal quote.
                        if (i + 1 < n && text[i + 1] == '"') { sb.Append('"'); i += 2; continue; }
                        inQuotes = false; i++; continue;
                    }
                    sb.Append(c); i++; continue;
                }

                switch (c)
                {
                    case '"': inQuotes = true; i++; continue;
                    case ',': fields.Add(sb.ToString()); sb.Clear(); i++; continue;
                    case '\r': i++; continue;                 // swallow CR (CRLF handled by LF)
                    case '\n':
                        fields.Add(sb.ToString()); sb.Clear();
                        records.Add(fields.ToArray()); fields.Clear();
                        i++; continue;
                    default: sb.Append(c); i++; continue;
                }
            }

            // Final record when the file does not end with a newline.
            if (sb.Length > 0 || fields.Count > 0)
            {
                fields.Add(sb.ToString());
                records.Add(fields.ToArray());
            }

            // Drop a trailing all-empty record produced by a terminal newline.
            if (records.Count > 0)
            {
                var last = records[^1];
                if (last.Length == 1 && string.IsNullOrEmpty(last[0])) records.RemoveAt(records.Count - 1);
            }

            return records;
        }

        /// <summary>Map a header row to column-name -> index (ordinal, case-insensitive).</summary>
        public static Dictionary<string, int> HeaderMap(string[] header)
        {
            var map = new Dictionary<string, int>(StringComparer.OrdinalIgnoreCase);
            for (int i = 0; i < header.Length; i++)
            {
                var name = header[i].Trim();
                if (name.Length > 0 && !map.ContainsKey(name)) map[name] = i;
            }
            return map;
        }

        /// <summary>Read a field by column name; returns null when absent or blank.</summary>
        public static string? Field(string[] row, Dictionary<string, int> map, string column)
        {
            if (!map.TryGetValue(column, out int idx) || idx >= row.Length) return null;
            var v = row[idx]?.Trim();
            return string.IsNullOrEmpty(v) ? null : v;
        }
    }
}
