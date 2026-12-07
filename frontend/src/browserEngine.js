export const browserMode = import.meta.env.VITE_ENGINE === 'browser';
let worker;
let nextID = 0;
const requests = new Map();
export function browserAPI(path, payload) {
  if (!worker) {
    worker = new Worker(`${import.meta.env.BASE_URL}python.worker.js`);
    worker.onmessage = ({ data }) => {
      if (data.type === 'status') {
        window.dispatchEvent(new CustomEvent('engine-status', { detail: data.message }));
        return;
      }
      const request = requests.get(data.id);
      if (!request) return;
      requests.delete(data.id);
      if (data.error) request.reject(new Error(data.error));
      else if (data.result?.image) {
        const bytes = Uint8Array.from(atob(data.result.image), c => c.charCodeAt(0));
        request.resolve(new Blob([bytes], { type: data.result.mime }));
      } else request.resolve(data.result);
    };
    worker.onerror = () => {
      const error = new Error('The Python worker stopped. Reload the page to restart the engine.');
      for (const request of requests.values()) request.reject(error);
      requests.clear();
      worker.terminate();
      worker = null;
    };
  }
  return new Promise((resolve, reject) => {
    const id = ++nextID;
    requests.set(id, { resolve, reject });
    worker.postMessage({ id, path, payload });
  });
}
