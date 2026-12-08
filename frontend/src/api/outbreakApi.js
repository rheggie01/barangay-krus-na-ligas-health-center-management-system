import api from "./axios";

export async function getOutbreakMonitoring() {

  const response = await api.get(
    "/surveillance/outbreak-monitoring"
  );

  return response.data;
}
