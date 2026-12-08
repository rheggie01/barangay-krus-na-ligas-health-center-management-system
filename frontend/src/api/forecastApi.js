import api from "./axios";


/* =========================================================
   DISEASE FORECASTS
========================================================= */

export const getDiseaseForecasts =
  async () => {
    const response =
      await api.get(
        "/forecasts/diseases"
      );

    return response.data;
  };


export const getDiseaseForecast =
  async (
    diseaseCode
  ) => {
    const response =
      await api.get(
        `/forecasts/diseases/${diseaseCode}`
      );

    return response.data;
  };


export const getDiseaseForecastCatalog =
  async ({
    includeSensitive = null,
  } = {}) => {
    const params =
      includeSensitive === null
        ? {}
        : {
            include_sensitive:
              includeSensitive,
          };

    const response =
      await api.get(
        "/forecasts/diseases/catalog",
        {
          params,
        }
      );

    return response.data;
  };



export async function getKNLDevelopmentForecasts() {

  const response = await api.get(
    "/forecasts/knl-development"
  );

  return response.data;
}
