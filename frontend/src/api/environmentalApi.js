
import api from "./axios";

export async function getEnvironmentalAnalytics(
  diseaseCode = "DENGUE"
) {

  const response = await api.get(
    "/surveillance/environmental",
    {
      params: {
        disease_code: diseaseCode
      }
    }
  );

  return response.data;
}
