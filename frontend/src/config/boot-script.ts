/**
 * The one inline script of the site, run in <head> before the first paint: the saved theme (and the
 * old names for it), and which first-visit loader to show. Its exact text is also what the staff
 * panel's Content-Security-Policy allows (lib/admin/front-door.ts), so it holds nothing that
 * changes from one request to the next.
 */
import { loaderPathMap } from "@/lib/page-loaders";

export const BOOT_SCRIPT = `try{var d=document.documentElement,K="freya-theme",S=localStorage.getItem(K),O=localStorage.getItem("ft-theme");if(S==="deep"||(!S&&O==="deep"))localStorage.setItem(K,"dark");else if(S==="matte"||(!S&&O==="matte"))localStorage.setItem(K,"light");var C=localStorage.getItem(K)||"dark",T=C==="system"?(matchMedia("(prefers-color-scheme: light)").matches?"light":"dark"):C==="light"?"light":"dark";d.dataset.theme=T;d.style.colorScheme=T;var bot=navigator.webdriver||/bot|crawl|spider|lighthouse/i.test(navigator.userAgent);if(location.pathname==="/"&&!location.hash&&!bot&&!sessionStorage.getItem("freya_splash_seen")){d.setAttribute("data-splash","on")}if(location.pathname.indexOf("/medicine")===0&&!location.hash&&!bot&&!sessionStorage.getItem("freya_capsule_seen")&&d.getAttribute("data-splash")!=="on"){d.setAttribute("data-capsule","on")}var P=${JSON.stringify(loaderPathMap)},pv=P[location.pathname.replace(/\\/+$/,"")];if(pv&&!location.hash&&!bot&&!sessionStorage.getItem("freya_pl_"+pv))d.setAttribute("data-pl",pv)}catch(e){}`;
