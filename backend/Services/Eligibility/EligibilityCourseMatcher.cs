using System.Text.RegularExpressions;

namespace JIITPlacement.Services.Eligibility
{
    /// <summary>
    /// Deterministic branch/course matching for the eligibility dashboard.
    ///
    /// Independent re-implementation of the established rule set (the site's
    /// jobeligibilitycourses rows are stored verbatim, e.g. "B.Tech - CSE",
    /// "M.Tech (Integrated) - ECE", "B.Tech - ECE-CS"). Matching is on a
    /// normalised form of the stored course name — no fuzzy scoring, no LLM.
    ///
    /// Canonical branches (JIIT): CSE, ECE, ECE-CS, EC-ACT, EE-VLSI, IT, BT.
    /// Anything the student types that is not one of those is treated as a
    /// verbatim course and only matches on an exact normalised equality —
    /// never a guess.
    /// </summary>
    public static class EligibilityCourseMatcher
    {
        public static string Normalize(string value) =>
            Regex.Replace((value ?? string.Empty).ToLowerInvariant().Replace('&', ' '), @"[^a-z0-9]+", " ")
                  .Trim();

        /// <summary>Program level derived from the stored course name itself.</summary>
        public static string? ProgramOf(string courseName)
        {
            string n = Normalize(courseName);
            if (n.Contains("integrated")) return "Integrated";
            if (n.StartsWith("m tech")) return "MTech";
            if (n.StartsWith("b tech")) return "B.Tech";
            if (n.StartsWith("mca")) return "MCA";
            if (n.StartsWith("bca")) return "BCA";
            return null;
        }

        /// <summary>
        /// Does a single recorded course row satisfy the student's branch/program?
        /// </summary>
        /// <param name="courseName">Raw coursename from the database.</param>
        /// <param name="branch">Canonical branch (CSE/ECE/ECE-CS/EC-ACT/EE-VLSI/IT/BT) or null.</param>
        /// <param name="program">Student program (B.Tech/Integrated/MTech/MCA) or null.</param>
        public static bool Matches(string courseName, string? branch, string? program)
        {
            string n = Normalize(courseName);
            if (n.Length == 0) return false;

            string? courseProgram = ProgramOf(courseName);
            if (program != null && courseProgram != null &&
                !string.Equals(program, courseProgram, StringComparison.OrdinalIgnoreCase))
                return false;

            // Program-only filter: a known program matches any row at that level.
            if (string.IsNullOrWhiteSpace(branch)) return program != null && courseProgram != null;

            switch (branch.Trim().ToUpperInvariant())
            {
                case "CSE":
                    return HasToken(n, "cse") || n.Contains("computer science") || n.Contains("computer engineering");
                case "ECE":
                    // Plain ECE must not swallow the specialised ECE-CS rows: those
                    // are their own branch and are matched only under "ECE-CS".
                    return (HasToken(n, "ece") && !HasToken(n, "cs")) ||
                           n.Contains("electronics and communication") ||
                           n.Contains("electronics and telecommunication");
                case "ECE-CS":
                    return HasToken(n, "ece") && HasToken(n, "cs");
                case "IT":
                    return HasToken(n, "it") || n.Contains("information technology");
                case "BT":
                    return HasToken(n, "bt") || n.Contains("biotech");
                case "EE-VLSI":
                    return n.Contains("vlsi");
                case "EC-ACT":
                    return (HasToken(n, "ec") && HasToken(n, "act")) || n.Contains("advanced communication");
                default:
                    // Unknown/verbatim course string: only an exact normalised
                    // match qualifies — never a guess.
                    return string.Equals(n, Normalize(branch), StringComparison.Ordinal);
            }
        }

        private static bool HasToken(string normalizedHaystack, string token) =>
            (" " + normalizedHaystack + " ").Contains(" " + token + " ", StringComparison.Ordinal);
    }
}
