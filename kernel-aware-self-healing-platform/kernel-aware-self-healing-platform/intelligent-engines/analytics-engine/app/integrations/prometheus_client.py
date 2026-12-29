import httpx

from app.config import settings

class PrometheusClient:

    def __init__(self):

        self.url = settings.prometheus_url
        self.timeout = int(settings.prometheus_timeout)

        self.http = httpx.Client(
            base_url=self.url,
            timeout=self.timeout
        )


    def query_instant(self, query: str, system_id: int):

        query = f'{query}{{system_id="{system_id}"}}'

        response = self.http.get(
            "/api/v1/query",
            params={"query": query}
        )

        response.raise_for_status()

        return response.json()


    def close(self):
        self.http.close()


    def query_range(
        self,
        metric: str,
        start: str,
        end: str,
        step: str,
        system_id: int
    ):
        query = f'{metric}{{system_id="{system_id}"}}'

        response = self.http.get(
            "/api/v1/query_range",
            params={
                "query": query,
                "start": start,
                "end": end,
                "step": step
            }
        )

        response.raise_for_status()

        return response.json()


    def query_multiple_instant(
            self,
            metrics: list[str],
            system_id: int
    ):
        if not metrics:
            raise ValueError("At least one metric must be provided")

        queries = [
            f'{metric}{{system_id="{system_id}"}}'
            for metric in metrics
        ]

        query = " or on(__name__) ".join(queries)

        response = self.http.get(
            "/api/v1/query",
            params={"query": query}
        )

        response.raise_for_status()

        return response.json()


    def query_multiple_range(
            self,
            metrics: list[str],
            system_id: int,
            start: str,
            end: str,
            step: str
    ):

        if not metrics:
            raise ValueError("At least one metric must be provided")

        queries = [
            f'{metric}{{system_id="{system_id}"}}'
            for metric in metrics
        ]

        query = " or on(__name__) ".join(queries)

        response = self.http.get(
            "/api/v1/query_range",
            params={
                "query": query,
                "start": start,
                "end": end,
                "step": stepprint
            }
        )

        response.raise_for_status()

        return response.json()
