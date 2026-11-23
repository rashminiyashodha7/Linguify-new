def determine_pathway(goal):
    """
    Implements the core requirement:
    IELTS-related goals -> IELTS (1-9 Band)
    General/School goals -> CEFR (A1-C2 Levels)
    """
    # Fix (D12): Interview Preparation is an IELTS-pathway goal (FR2)
    ielts_drivers = ["IELTS Exam", "Working Purpose", "Interview Preparation"]
    
    if goal in ielts_drivers:
        return "IELTS"
    return "CEFR"
