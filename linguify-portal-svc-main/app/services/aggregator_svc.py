import requests
from config import Config

class PortalAggregator:
    @staticmethod
    def get_class_performance():
        """Fetches aggregated student performance from the Learning Svc."""
        try:
            # In production, we'd filter by a class_id
            response = requests.get(f"{Config.LEARNING_URL}/stats/global")
            return response.json()
        except Exception as e:
            return {"error": f"Connection to Learning Service failed: {str(e)}"}

    @staticmethod
    def get_candidate_rankings(pathway):
        """Fetches the top candidates for recruiters based on the Improvement Index."""
        try:
            response = requests.get(f"{Config.LEARNING_URL}/rankings/{pathway}")
            return response.json()
        except Exception as e:
            return {"error": "Could not fetch rankings"}