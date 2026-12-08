
import api from "./axios";

export async function getEnvironmentalAnalytics(
  diseaseCode = "DENGUE",
  filters = {}
) {

  const response = await api.get(
    "/surveillance/environmental",
    {
      params: {
        disease_code: diseaseCode,
        ...filters
      }
    }
  );

  return response.data;
}


export async function getLiveWeather(
  forceRefresh = false,
  signal
) {
  const response = await api.get(
    "/surveillance/live-weather",
    {
      params: {
        force_refresh: forceRefresh
      },
      signal,
      timeout: 20000
    }
  );

  return response.data;
}
