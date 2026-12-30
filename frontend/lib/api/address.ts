const LOCAL_API = "http://127.0.0.1:8000";

/**
 * Where the browser finds the API, from NEXT_PUBLIC_API_URL. Empty for "same-origin", which means
 * under the address of this website. Anything else that is no web address stops the build.
 */
export function apiAddress(setting: string | undefined): string {
  if (setting === "same-origin") return "";
  const address = (setting || LOCAL_API).replace(/\/$/, "");
  if (!/^https?:\/\//.test(address) || !URL.canParse(address)) {
    throw new Error(
      `NEXT_PUBLIC_API_URL must be "same-origin" or start with http:// or https://`,
    );
  }
  return address;
}

/** Where this website passes requests on to. Read when building; the browser never sees it. */
export function proxyAddress(
  setting: string | undefined,
  publicSetting: string | undefined,
): string {
  return apiAddress(setting || apiAddress(publicSetting) || LOCAL_API);
}
