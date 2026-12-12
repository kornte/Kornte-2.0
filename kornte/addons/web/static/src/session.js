const globalObj = typeof globalThis !== "undefined" ? globalThis : (typeof window !== "undefined" ? window : {});
const info =
    (typeof kornte !== "undefined" && kornte?.__session_info__) ||
    globalObj.kornte?.__session_info__ ||
    {};

export const session = info;
if (typeof kornte !== "undefined" && kornte?.__session_info__) {
    delete kornte.__session_info__;
}
if (globalObj.kornte?.__session_info__) {
    delete globalObj.kornte.__session_info__;
}
