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
    /// Canonical branches (JIIT): CSE, ECE, ECE-CS, EC-ACT, EE-VLSI, IT, BT
    /// for B.Tech/Integrated, plus the recorded M.Tech codes AI&amp;DS, R&amp;AI and
    /// VLSI. Anything the student types that is not one of those is treated as
    /// a verbatim course and only matches on an exact normalised equality (or,
    /// for branchless programs like MCA, on the program recorded in the course
    /// name itself) — never a guess.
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
                    return HasToken(n, "cse") || n.Contains("computer science") ||
                           n.Contains("computer engineering") || n.Contains("information security");
                case "ECE":
                    // Plain ECE must not swallow the specialised ECE-CS rows: those
                    // are their own branch and are matched only under "ECE-CS".
                    // Normalize() turns "&" into a space, so the recorded long-form
                    // names ("Electronics & Communication Engineering") arrive as
                    // "electronics communication engineering" — both the "and" and
                    // the ampersand spellings have to be matched explicitly.
                    return (HasToken(n, "ece") && !HasToken(n, "cs")) ||
                           n.Contains("electronics and communication") ||
                           n.Contains("electronics communication") ||
                           n.Contains("electronics and telecommunication") ||
                           n.Contains("electronics telecommunication") ||
                           n.Contains("electronics electrical communication");
                case "ECE-CS":
                    return HasToken(n, "ece") && HasToken(n, "cs");
                case "IT":
                    return HasToken(n, "it") || n.Contains("information technology");
                case "BT":
                    return HasToken(n, "bt") || n.Contains("biotech") || n.Contains("bio technology");
                case "EE-VLSI":
                case "VLSI": // M.Tech branch code — same recorded discipline ("M.Tech. - VLSI")
                    return n.Contains("vlsi");
                case "EC-ACT":
                    return (HasToken(n, "ec") && HasToken(n, "act")) || n.Contains("advanced communication");
                case "AI&DS": // M.Tech branch code — "M.Tech. - AI&DS", "... Artificial Intelligence, Data Science"
                    return n.Contains("ai ds") ||
                           (n.Contains("artificial intelligence") && n.Contains("data science"));
                case "R&AI": // M.Tech branch code — "M.Tech. - R&AI"
                    return (HasToken(n, "r") && HasToken(n, "ai")) || n.Contains("r ai");
                default:
                    // Unknown/verbatim course string: an exact normalised match,
                    // OR the branch carrying the program itself — MCA students
                    // send course="MCA" (no branch dimension) and must match
                    // every recorded MCA row regardless of its label.
                    return string.Equals(n, Normalize(branch), StringComparison.Ordinal) ||
                           (courseProgram != null &&
                            string.Equals(branch.Trim(), courseProgram, StringComparison.OrdinalIgnoreCase));
            }
        }

        private static bool HasToken(string normalizedHaystack, string token) =>
            (" " + normalizedHaystack + " ").Contains(" " + token + " ", StringComparison.Ordinal);
    }
}
