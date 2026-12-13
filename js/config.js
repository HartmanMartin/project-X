/* The frontend and API are served by the same Flask process during local use.
   Override window.API_BASE_URL only when deploying the frontend separately. */
const API_BASE_URL = (window.API_BASE_URL || "http://127.[http://127.0.0.1:8000](http://127.0.0.1:8000).0.1:8000").replace(/\/$/, "");