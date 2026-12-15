#!/usr/bin/env python3
"""Generate the squares-style GitHub profile README cards.

Original implementation: every card is a self-contained animated SVG made of
contribution-style squares (CSS keyframes only, no JavaScript), rendered in
dark + light variants. Live GitHub numbers are fetched when possible and
cached in profile/data.json, so a failed fetch never shows fake numbers.

Usage: python3 profile/build.py [--no-fetch]
Deps: stdlib only.
"""
import datetime
import json
import math
import os
import random
import sys
import urllib.request
import urllib.error
from pathlib import Path
from xml.sax.saxutils import escape


ROOT = Path(__file__).resolve().parent.parent
PROFILE = ROOT / "profile"
ASSETS = ROOT / "assets"
LOOP = 12  # seconds

THEMES = {
    "light": {
        "bg": "#FBF3EC", "card": "#FFF9F3", "border": "#EAD3CC",
        "text": "#1E0B0C", "muted": "#7A5E5A", "accent": "#C1271F",
        "empty": "#F1E2DD",
        "scale": ["#F1E2DD", "#F7C6BF", "#F08A80", "#E1141A", "#9A0B10"],
        "portrait": ["#F6E7E1", "#F9D9D2", "#F7C6BF", "#F08A80",
                     "#E8544A", "#C1271F", "#8F0E13"],
        "tile": "#FFF3EA",
    },
    "dark": {
        "bg": "#140A0B", "card": "#1C0E10", "border": "#2E1A1C",
        "text": "#FBF3EC", "muted": "#A98F8B", "accent": "#FF5A5E",
        "empty": "#24100F",
        "scale": ["#24100F", "#5A0D12", "#9A1218", "#E1141A", "#FF5A5E"],
        "portrait": ["#24100F", "#FFC9BC", "#FFA08F", "#FF6B5E",
                     "#E1141A", "#B91C22", "#7A141A"],
        "tile": "#241214",
    },
}

LANG_COLORS = {
    "HTML": "#E34C26", "CSS": "#663399", "JavaScript": "#E8B90F",
    "TypeScript": "#3178C6", "Python": "#3572A5", "PHP": "#777BB4",
    "Dart": "#00B4AB", "Shell": "#89E051", "Dockerfile": "#384D54",
    "Procfile": "#8A6D3B", "Java": "#B07219", "C++": "#F34B7D",
}

PIXEL_FONT = {
    "A": ["01110", "10001", "10001", "11111", "10001", "10001", "10001"],
    "B": ["11110", "10001", "10001", "11110", "10001", "10001", "11110"],
    "H": ["10001", "10001", "10001", "11111", "10001", "10001", "10001"],
    "I": ["11111", "00100", "00100", "00100", "00100", "00100", "11111"],
    "R": ["11110", "10001", "10001", "11110", "10100", "10010", "10001"],
    "M": ["10001", "11011", "10101", "10101", "10001", "10001", "10001"],
    "U": ["10001", "10001", "10001", "10001", "10001", "10001", "01110"],
    "N": ["10001", "11001", "10101", "10011", "10001", "10001", "10001"],
    " ": ["00000"] * 7,
}

# Brand logo paths (Simple Icons, CC0), viewBox 0 0 24 24.
LOGO_PATHS = {
    "javascript": "M0 0h24v24H0V0zm22.034 18.276c-.175-1.095-.888-2.015-3.003-2.873-.736-.345-1.554-.585-1.797-1.14-.091-.33-.105-.51-.046-.705.15-.646.915-.84 1.515-.66.39.12.75.42.976.9 1.034-.676 1.034-.676 1.755-1.125-.27-.42-.404-.601-.586-.78-.63-.705-1.469-1.065-2.834-1.034l-.705.089c-.676.165-1.32.525-1.71 1.005-1.14 1.291-.811 3.541.569 4.471 1.365 1.02 3.361 1.244 3.616 2.205.24 1.17-.87 1.545-1.966 1.41-.811-.18-1.26-.586-1.755-1.336l-1.83 1.051c.21.48.45.689.81 1.109 1.74 1.756 6.09 1.666 6.871-1.004.029-.09.24-.705.074-1.65l.046.067zm-8.983-7.245h-2.248c0 1.938-.009 3.864-.009 5.805 0 1.232.063 2.363-.138 2.711-.33.689-1.18.601-1.566.48-.396-.196-.597-.466-.83-.855-.063-.105-.11-.196-.127-.196l-1.825 1.125c.305.63.75 1.172 1.324 1.517.855.51 2.004.675 3.207.405.783-.226 1.458-.691 1.811-1.411.51-.93.402-2.07.397-3.346.012-2.054 0-4.109 0-6.179l.004-.056z",
    "dart": "M4.105 4.105S9.158 1.58 11.684.316a3.079 3.079 0 0 1 1.481-.315c.766.047 1.677.788 1.677.788L24 9.948v9.789h-4.263V24H9.789l-9-9C.303 14.5 0 13.795 0 13.105c0-.319.18-.818.316-1.105l3.789-7.895zm.679.679v11.787c.002.543.021 1.024.498 1.508L10.204 23h8.533v-4.263L4.784 4.784zm12.055-.678c-.899-.896-1.809-1.78-2.74-2.643-.302-.267-.567-.468-1.07-.462-.37.014-.87.195-.87.195L6.341 4.105l10.498.001z",
    "flutter": "M14.314 0L2.3 12 6 15.7 21.684.013h-7.357zm.014 11.072L7.857 17.53l6.47 6.47H21.7l-6.46-6.468 6.46-6.46h-7.37z",
    "php": "M7.01 10.207h-.944l-.515 2.648h.838c.556 0 .97-.105 1.242-.314.272-.21.455-.559.55-1.049.092-.47.05-.802-.124-.995-.175-.193-.523-.29-1.047-.29zM12 5.688C5.373 5.688 0 8.514 0 12s5.373 6.313 12 6.313S24 15.486 24 12c0-3.486-5.373-6.312-12-6.312zm-3.26 7.451c-.261.25-.575.438-.917.551-.336.108-.765.164-1.285.164H5.357l-.327 1.681H3.652l1.23-6.326h2.65c.797 0 1.378.209 1.744.628.366.418.476 1.002.33 1.752a2.836 2.836 0 0 1-.305.847c-.143.255-.33.49-.561.703zm4.024.715l.543-2.799c.063-.318.039-.536-.068-.651-.107-.116-.336-.174-.687-.174H11.46l-.704 3.625H9.388l1.23-6.327h1.367l-.327 1.682h1.218c.767 0 1.295.134 1.586.401s.378.7.263 1.299l-.572 2.944h-1.389zm7.597-2.265a2.782 2.782 0 0 1-.305.847c-.143.255-.33.49-.561.703a2.44 2.44 0 0 1-.917.551c-.336.108-.765.164-1.286.164h-1.18l-.327 1.682h-1.378l1.23-6.326h2.649c.797 0 1.378.209 1.744.628.366.417.477 1.001.331 1.751zM17.766 10.207h-.943l-.516 2.648h.838c.557 0 .971-.105 1.242-.314.272-.21.455-.559.551-1.049.092-.47.049-.802-.125-.995s-.524-.29-1.047-.29z",
    "python": "M11.858 0c-.978.005-1.913.088-2.736.234C6.7.662 6.26 1.558 6.26 3.21v2.182h5.725v.727H4.111c-1.664 0-3.121 1-3.577 2.903-.526 2.181-.549 3.542 0 5.82.407 1.694 1.379 2.902 3.043 2.902h1.969v-2.616c0-1.89 1.635-3.557 3.576-3.557h5.72c1.591 0 2.862-1.31 2.862-2.91v-5.45c0-1.553-1.309-2.718-2.863-2.977A18 18 0 0 0 11.858 0M8.762 1.755c.591 0 1.074.491 1.074 1.095 0 .601-.483 1.087-1.074 1.087A1.08 1.08 0 0 1 7.688 2.85c0-.604.48-1.095 1.074-1.095m9.656 4.364v2.543c0 1.971-1.671 3.63-3.577 3.63H9.122c-1.566 0-2.862 1.34-2.862 2.91v5.452c0 1.551 1.349 2.464 2.862 2.91 1.813.532 3.55.628 5.72 0 1.44-.418 2.862-1.258 2.862-2.91V18.47h-5.719v-.727h8.582c1.664 0 2.284-1.16 2.862-2.903.598-1.793.573-3.518 0-5.819-.41-1.656-1.196-2.903-2.862-2.903zm-3.216 13.807a1.08 1.08 0 0 1 1.074 1.088c0 .604-.48 1.094-1.074 1.094-.592 0-1.075-.49-1.075-1.094 0-.601.483-1.088 1.075-1.088",
    "html5": "M1.5 0h21l-1.91 21.563L11.977 24l-8.564-2.438L1.5 0zm7.031 9.75l-.232-2.718 10.059.003.23-2.622L5.412 4.41l.698 8.01h9.126l-.326 3.426-2.91.804-2.955-.81-.188-2.11H6.248l.33 4.171L12 19.351l5.379-1.443.744-8.157H8.531z",
    "css": "M0 0v20.16A3.84 3.84 0 0 0 3.84 24h16.32A3.84 3.84 0 0 0 24 20.16V3.84A3.84 3.84 0 0 0 20.16 0Zm14.256 13.08c1.56 0 2.28 1.08 2.304 2.64h-1.608c.024-.288-.048-.6-.144-.84-.096-.192-.288-.264-.552-.264-.456 0-.696.264-.696.84-.024.576.288.888.768 1.08.72.288 1.608.744 1.92 1.296q.432.648.432 1.656c0 1.608-.912 2.592-2.496 2.592-1.656 0-2.4-1.032-2.424-2.688h1.68c0 .792.264 1.176.792 1.176.264 0 .456-.072.552-.24.192-.312.24-1.176-.048-1.512-.312-.408-.912-.6-1.32-.816q-.828-.396-1.224-.936c-.24-.36-.36-.888-.36-1.536 0-1.44.936-2.472 2.424-2.448m5.4 0c1.584 0 2.304 1.08 2.328 2.64h-1.608c0-.288-.048-.6-.168-.84-.096-.192-.264-.264-.528-.264-.48 0-.72.264-.72.84s.288.888.792 1.08c.696.288 1.608.744 1.92 1.296.264.432.408.984.408 1.656.024 1.608-.888 2.592-2.472 2.592-1.68 0-2.424-1.056-2.448-2.688h1.68c0 .744.264 1.176.792 1.176.264 0 .456-.072.552-.24.216-.312.264-1.176-.048-1.512-.288-.408-.888-.6-1.32-.816-.552-.264-.96-.576-1.2-.936s-.36-.888-.36-1.536c-.024-1.44.912-2.472 2.4-2.448m-11.031.018c.711-.006 1.419.198 1.839.63.432.432.672 1.128.648 1.992H9.336c.024-.456-.096-.792-.432-.96-.312-.144-.768-.048-.888.24-.12.264-.192.576-.168.864v3.504c0 .744.264 1.128.768 1.128a.65.65 0 0 0 .552-.264c.168-.24.192-.552.168-.84h1.776c.096 1.632-.984 2.712-2.568 2.688-1.536 0-2.496-.864-2.472-2.472v-4.032c0-.816.24-1.44.696-1.848.432-.408 1.146-.624 1.857-.63",
    "typescript": "M1.125 0C.502 0 0 .502 0 1.125v21.75C0 23.498.502 24 1.125 24h21.75c.623 0 1.125-.502 1.125-1.125V1.125C24 .502 23.498 0 22.875 0zm17.363 9.75c.612 0 1.154.037 1.627.111a6.38 6.38 0 0 1 1.306.34v2.458a3.95 3.95 0 0 0-.643-.361 5.093 5.093 0 0 0-.717-.26 5.453 5.453 0 0 0-1.426-.2c-.3 0-.573.028-.819.086a2.1 2.1 0 0 0-.623.242c-.17.104-.3.229-.393.374a.888.888 0 0 0-.14.49c0 .196.053.373.156.529.104.156.252.304.443.444s.423.276.696.41c.273.135.582.274.926.416.47.197.892.407 1.266.628.374.222.695.473.963.753.268.279.472.598.614.957.142.359.214.776.214 1.253 0 .657-.125 1.21-.373 1.656a3.033 3.033 0 0 1-1.012 1.085 4.38 4.38 0 0 1-1.487.596c-.566.12-1.163.18-1.79.18a9.916 9.916 0 0 1-1.84-.164 5.544 5.544 0 0 1-1.512-.493v-2.63a5.033 5.033 0 0 0 3.237 1.2c.333 0 .624-.03.872-.09.249-.06.456-.144.623-.25.166-.108.29-.234.373-.38a1.023 1.023 0 0 0-.074-1.089 2.12 2.12 0 0 0-.537-.5 5.597 5.597 0 0 0-.807-.444 27.72 27.72 0 0 0-1.007-.436c-.918-.383-1.602-.852-2.053-1.405-.45-.553-.676-1.222-.676-2.005 0-.614.123-1.141.369-1.582.246-.441.58-.804 1.004-1.089a4.494 4.494 0 0 1 1.47-.629 7.536 7.536 0 0 1 1.77-.201zm-15.113.188h9.563v2.166H9.506v9.646H6.789v-9.646H3.375z",
    "mysql": "M16.405 5.501c-.115 0-.193.014-.274.033v.013h.014c.054.104.146.18.214.273.054.107.1.214.154.32l.014-.015c.094-.066.14-.172.14-.333-.04-.047-.046-.094-.08-.14-.04-.067-.126-.1-.18-.153zM5.77 18.695h-.927a50.854 50.854 0 00-.27-4.41h-.008l-1.41 4.41H2.45l-1.4-4.41h-.01a72.892 72.892 0 00-.195 4.41H0c.055-1.966.192-3.81.41-5.53h1.15l1.335 4.064h.008l1.347-4.064h1.095c.242 2.015.384 3.86.428 5.53zm4.017-4.08c-.378 2.045-.876 3.533-1.492 4.46-.482.716-1.01 1.073-1.583 1.073-.153 0-.34-.046-.566-.138v-.494c.11.017.24.026.386.026.268 0 .483-.075.647-.222.197-.18.295-.382.295-.605 0-.155-.077-.47-.23-.944L6.23 14.615h.91l.727 2.36c.164.536.233.91.205 1.123.4-1.064.678-2.227.835-3.483zm12.325 4.08h-2.63v-5.53h.885v4.85h1.745zm-3.32.135l-1.016-.5c.09-.076.177-.158.255-.25.433-.506.648-1.258.648-2.253 0-1.83-.718-2.746-2.155-2.746-.704 0-1.254.232-1.65.697-.43.508-.646 1.256-.646 2.245 0 .972.19 1.686.574 2.14.35.41.877.615 1.583.615.264 0 .506-.033.725-.098l1.325.772.36-.622zM15.5 17.588c-.225-.36-.337-.94-.337-1.736 0-1.393.424-2.09 1.27-2.09.443 0 .77.167.977.5.224.362.336.936.336 1.723 0 1.404-.424 2.108-1.27 2.108-.445 0-.77-.167-.978-.5zm-1.658-.425c0 .47-.172.856-.516 1.156-.344.3-.803.45-1.384.45-.543 0-1.064-.172-1.573-.515l.237-.476c.438.22.833.328 1.19.328.332 0 .593-.073.783-.22a.754.754 0 00.3-.615c0-.33-.23-.61-.648-.845-.388-.213-1.163-.657-1.163-.657-.422-.307-.632-.636-.632-1.177 0-.45.157-.81.47-1.085.315-.278.72-.415 1.22-.415.512 0 .98.136 1.4.41l-.213.476a2.726 2.726 0 00-1.064-.23c-.283 0-.502.068-.654.206a.685.685 0 00-.248.524c0 .328.234.61.666.85.393.215 1.187.67 1.187.67.433.305.648.63.648 1.168zm9.382-5.852c-.535-.014-.95.04-1.297.188-.1.04-.26.04-.274.167.055.053.063.14.11.214.08.134.218.313.346.407.14.11.28.216.427.31.26.16.555.255.81.416.145.094.293.213.44.313.073.05.12.14.214.172v-.02c-.046-.06-.06-.147-.105-.214-.067-.067-.134-.127-.2-.193a3.223 3.223 0 00-.695-.675c-.214-.146-.682-.35-.77-.595l-.013-.014c.146-.013.32-.066.46-.106.227-.06.435-.047.67-.106.106-.027.213-.06.32-.094v-.06c-.12-.12-.21-.283-.334-.395a8.867 8.867 0 00-1.104-.823c-.21-.134-.476-.22-.697-.334-.08-.04-.214-.06-.26-.127-.12-.146-.19-.34-.275-.514a17.69 17.69 0 01-.547-1.163c-.12-.262-.193-.523-.34-.763-.69-1.137-1.437-1.826-2.586-2.5-.247-.14-.543-.2-.856-.274-.167-.008-.334-.02-.5-.027-.11-.047-.216-.174-.31-.235-.38-.24-1.364-.76-1.644-.072-.18.434.267.862.422 1.082.115.153.26.328.34.5.047.116.06.235.107.356.106.294.207.622.347.897.073.14.153.287.247.413.054.073.146.107.167.227-.094.136-.1.334-.154.5-.24.757-.146 1.693.194 2.25.107.166.362.534.703.393.3-.12.234-.5.32-.835.02-.08.007-.133.048-.187v.015c.094.188.188.367.274.555.206.328.566.668.867.895.16.12.287.328.487.402v-.02h-.015c-.043-.058-.1-.086-.154-.133a3.445 3.445 0 01-.35-.4 8.76 8.76 0 01-.747-1.218c-.11-.21-.202-.436-.29-.643-.04-.08-.04-.2-.107-.24-.1.146-.247.273-.32.453-.127.288-.14.642-.188 1.01-.027.007-.014 0-.027.014-.214-.052-.287-.274-.367-.46-.2-.475-.233-1.238-.06-1.785.047-.14.247-.582.167-.716-.042-.127-.174-.2-.247-.303a2.478 2.478 0 01-.24-.427c-.16-.374-.24-.788-.414-1.162-.08-.173-.22-.354-.334-.513-.127-.18-.267-.307-.368-.52-.033-.073-.08-.194-.027-.274.014-.054.042-.075.094-.09.088-.072.335.022.422.062.247.1.455.194.662.334.094.066.195.193.315.226h.14c.214.047.455.014.655.073.355.114.675.28.962.46a5.953 5.953 0 012.085 2.286c.08.154.115.295.188.455.14.33.313.663.455.982.14.315.275.636.476.897.1.14.502.213.682.286.133.06.34.115.46.188.23.14.454.3.67.454.11.076.443.243.463.378z",
    "git": "M13.09 23.549a1.54 1.54 0 0 1-2.18 0L.451 13.089a1.54 1.54 0 0 1 0-2.179l7.191-7.19 2.733 2.733a1.85 1.85 0 0 0 .964 2.326v6.66a1.849 1.849 0 1 0 1.54 0V8.957l2.508 2.508a1.85 1.85 0 1 0 1.09-1.09l-2.634-2.634a1.85 1.85 0 0 0-2.378-2.377L8.73 2.63 10.91.451a1.54 1.54 0 0 1 2.179 0l10.459 10.46a1.54 1.54 0 0 1 0 2.179z",
    "github": "M12 .297c-6.63 0-12 5.373-12 12 0 5.303 3.438 9.8 8.205 11.385.6.113.82-.258.82-.577 0-.285-.01-1.04-.015-2.04-3.338.724-4.042-1.61-4.042-1.61C4.422 18.07 3.633 17.7 3.633 17.7c-1.087-.744.084-.729.084-.729 1.205.084 1.838 1.236 1.838 1.236 1.07 1.835 2.809 1.305 3.495.998.108-.776.417-1.305.76-1.605-2.665-.3-5.466-1.332-5.466-5.93 0-1.31.465-2.38 1.235-3.22-.135-.303-.54-1.523.105-3.176 0 0 1.005-.322 3.3 1.23.96-.267 1.98-.399 3-.405 1.02.006 2.04.138 3 .405 2.28-1.552 3.285-1.23 3.285-1.23.645 1.653.24 2.873.12 3.176.765.84 1.23 1.91 1.23 3.22 0 4.61-2.805 5.625-5.475 5.92.42.36.81 1.096.81 2.22 0 1.606-.015 2.896-.015 3.286 0 .315.21.69.825.57C20.565 22.092 24 17.592 24 12.297c0-6.627-5.373-12-12-12",
    "cloudflare": "M16.5088 16.8447c.1475-.5068.0908-.9707-.1553-1.3154-.2246-.3164-.6045-.499-1.0615-.5205l-8.6592-.1123a.1559.1559 0 0 1-.1333-.0713c-.0283-.042-.0351-.0986-.021-.1553.0278-.084.1123-.1484.2036-.1562l8.7359-.1123c1.0351-.0489 2.1601-.8868 2.5537-1.9136l.499-1.3013c.0215-.0561.0293-.1128.0147-.168-.5625-2.5463-2.835-4.4453-5.5499-4.4453-2.5039 0-4.6284 1.6177-5.3876 3.8614-.4927-.3658-1.1187-.5625-1.794-.499-1.2026.119-2.1665 1.083-2.2861 2.2856-.0283.31-.0069.6128.0635.894C1.5683 13.171 0 14.7754 0 16.752c0 .1748.0142.3515.0352.5273.0141.083.0844.1475.1689.1475h15.9814c.0909 0 .1758-.0645.2032-.1553l.12-.4268zm2.7568-5.5634c-.0771 0-.1611 0-.2383.0112-.0566 0-.1054.0415-.127.0976l-.3378 1.1744c-.1475.5068-.0918.9707.1543 1.3164.2256.3164.6055.498 1.0625.5195l1.8437.1133c.0557 0 .1055.0263.1329.0703.0283.043.0351.1074.0214.1562-.0283.084-.1132.1485-.204.1553l-1.921.1123c-1.041.0488-2.1582.8867-2.5527 1.914l-.1406.3585c-.0283.0713.0215.1416.0986.1416h6.5977c.0771 0 .1474-.0489.169-.126.1122-.4082.1757-.837.1757-1.2803 0-2.6025-2.125-4.727-4.7344-4.727",
}
LOGO_COLORS = {
    "javascript": "#F7DF1E", "dart": "#0175C2", "flutter": "#02569B",
    "php": "#777BB4", "python": "#3776AB", "html5": "#E34F26",
    "css": "#663399", "typescript": "#3178C6", "mysql": "#4479A1",
    "git": "#F05032", "cloudflare": "#F38020",
}
# letter cut-outs in these marks need a backing colour behind the path
LOGO_BACKING = {"javascript": "#000000", "typescript": "#FFFFFF"}
STACK_LOGOS = {
    "JavaScript": ["javascript"], "Dart / Flutter": ["dart", "flutter"],
    "PHP": ["php"], "Python": ["python"], "HTML / CSS": ["html5", "css"],
    "MySQL / SQL": ["mysql"], "Git / GitHub": ["git", "github"],
    "Cloudflare": ["cloudflare"],
}
LANG_LOGOS = {"HTML": "html5", "CSS": "css", "JavaScript": "javascript",
              "TypeScript": "typescript", "Python": "python", "PHP": "php",
              "Dart": "dart"}


def logo(name, x, y, size, theme, delay=0.0):
    """One brand logo at (x, y) with the given pixel size."""
    fill = THEMES[theme]["text"] if name == "github" else LOGO_COLORS.get(name, "#888888")
    backing = LOGO_BACKING.get(name)
    rect = (f'<rect width="24" height="24" rx="3" fill="{backing}"/>'
            if backing else "")
    return (f'<g class="fade" style="--d:{delay:.2f}s" '
            f'transform="translate({x:.1f} {y:.1f}) scale({size / 24:.4f})">'
            f'{rect}<path d="{LOGO_PATHS[name]}" fill="{fill}"/></g>')


CSS = """
text{font-family:ui-monospace,'SF Mono',Menlo,Consolas,'Liberation Mono',monospace}
.sq{transform-box:fill-box;transform-origin:center;animation:pop 12s ease-in-out infinite;animation-delay:calc(var(--d,0s) - 12s)}
@keyframes pop{0%{opacity:0;transform:scale(.2)}5%{opacity:1;transform:scale(1)}84%{opacity:1;transform:scale(1)}92%,100%{opacity:0;transform:scale(.55)}}
.fade{animation:fade 12s ease-in-out infinite;animation-delay:calc(var(--d,0s) - 12s)}
@keyframes fade{0%{opacity:0}6%{opacity:1}84%{opacity:1}92%,100%{opacity:0}}
@media (prefers-reduced-motion:reduce){.sq,.fade{animation:none!important;opacity:1!important;transform:none!important}}
"""


def esc(s):
    return escape(str(s), {'"': "&quot;"})


def sq(x, y, s, fill, delay=0.0, rx=2):
    return (f'<rect class="sq" style="--d:{delay:.2f}s" x="{x:.1f}" y="{y:.1f}" '
            f'width="{s:.1f}" height="{s:.1f}" rx="{rx}" fill="{fill}"/>')


def txt(x, y, s, size, fill, delay=0.0, weight="400", anchor="start", cls="fade"):
    return (f'<text class="{cls}" style="--d:{delay:.2f}s" x="{x:.1f}" y="{y:.1f}" '
            f'font-size="{size}" font-weight="{weight}" fill="{fill}" '
            f'text-anchor="{anchor}">{esc(s)}</text>')


def wrap_text(s, max_chars):
    words, lines, cur = str(s).split(), [], ""
    for w in words:
        if len(cur) + len(w) + 1 > max_chars and cur:
            lines.append(cur)
            cur = w
        else:
            cur = f"{cur} {w}".strip()
    if cur:
        lines.append(cur)
    return lines


def svg_doc(w, h, theme, body, title):
    t = THEMES[theme]
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" '
        f'viewBox="0 0 {w} {h}" role="img" aria-label="{esc(title)}">'
        f"<title>{esc(title)}</title><style>{CSS}</style>"
        f'<rect x="1" y="1" width="{w-2}" height="{h-2}" rx="18" '
        f'fill="{t["card"]}" stroke="{t["border"]}" stroke-width="2"/>'
        + "".join(body) + "</svg>\n"
    )


def card_title(t, label, x=36, y=52):
    out = [sq(x, y - 16, 14, t["scale"][3], 0.05),
           sq(x + 20, y - 16, 14, t["scale"][2], 0.12),
           sq(x + 40, y - 16, 14, t["scale"][1], 0.19),
           txt(x + 68, y, label, 21, t["muted"], 0.15, weight="700")]
    return out


def header_card(cfg, data, theme):
    t = THEMES[theme]
    body = []
    # faint scattered graph squares in the background
    rng = random.Random(7)
    for _ in range(90):
        gx, gy = rng.randrange(0, 122), rng.randrange(0, 34)
        body.append(sq(24 + gx * 10.2, 18 + gy * 10.2, 7, t["empty"],
                       0.2 + rng.random() * 0.9, rx=1.6))
    # name in 5x7 pixel letters, centred
    name = cfg["display_name"].upper()
    px, gap = 15, 22
    letter_w = 5 * (px + 2) - 2
    total_w = len(name) * letter_w + (len(name) - 1) * gap
    nx, ny = (1280 - total_w) / 2, 52
    rng = random.Random(42)
    for li, ch in enumerate(name):
        glyph = PIXEL_FONT.get(ch, PIXEL_FONT[" "])
        for gy in range(7):
            for gx in range(5):
                x = nx + li * (letter_w + gap) + gx * (px + 2)
                y = ny + gy * (px + 2)
                if glyph[gy][gx] == "1":
                    body.append(sq(x, y, px, t["scale"][3],
                                   0.5 + (li * 5 + gx) * 0.03 + gy * 0.02, rx=2.5))
                elif rng.random() < 0.16:  # faint random graph behind letters
                    body.append(sq(x, y, px, t["empty"],
                                   0.3 + rng.random() * 0.8, rx=2.5))
    body.append(txt(640, 224, cfg["tagline"], 36, t["text"], 1.15,
                    weight="700", anchor="middle"))
    body.append(txt(640, 264, cfg["location"], 21, t["muted"], 1.3,
                    anchor="middle"))
    body.append(txt(640, 298, "$ " + cfg["status"], 19, t["accent"], 1.45,
                    anchor="middle"))
    # contribution strip, centred
    total = data["stats"]["contributions_last_year"]
    body.append(txt(640, 344,
                    f"{total:,} contributions in the last year", 19,
                    t["muted"], 1.6, anchor="middle"))
    days = data["contributions"][-100:]
    strip_w = len(days) * 10.4 - 2.4
    sx = (1280 - strip_w) / 2
    for i, day in enumerate(days):
        lvl = min(4, day.get("level", 0))
        body.append(sq(sx + i * 10.4, 360, 8, t["scale"][lvl],
                       1.5 + i * 0.012, rx=1.6))
    return svg_doc(1280, 396, theme, body, f"{name} - {cfg['tagline']}")


def about_card(cfg, data, theme):
    t = THEMES[theme]
    body = card_title(t, "$ git log --oneline")
    rows = cfg["about"]
    top, rh = 96, 47
    # branch line
    body.append(f'<rect class="fade" style="--d:.2s" x="66" y="{top - 8}" '
                f'width="3" height="{rh * (len(rows) - 1) + 16}" fill="{t["border"]}"/>')
    for i, row in enumerate(rows):
        y = top + i * rh
        d = 0.3 + i * 0.22
        body.append(sq(60, y - 13, 15, t["scale"][3] if i == 0 else t["scale"][2], d, rx=3))
        body.append(txt(96, y, row["hash"], 19, t["accent"], d + 0.05, weight="700"))
        msg = row["message"]
        if len(msg) > 84:
            msg = msg[:83] + "…"
        body.append(txt(196, y, msg, 19, t["text"], d + 0.1))
        body.append(txt(1244, y, row["date"], 17, t["muted"], d + 0.15, anchor="end"))
        if row.get("head"):
            body.append(txt(96, y + 24, "HEAD -> main", 15, t["muted"], d + 0.12))
    return svg_doc(1280, 96 + rh * len(rows) + 26, theme, body, "About - git log")


def stack_card(cfg, data, theme):
    t = THEMES[theme]
    body = card_title(t, "stack")
    tw, th, gap, x0, y0 = 290, 104, 16, 36, 84
    for i, item in enumerate(cfg["stack"]):
        col, row = i % 4, i // 4
        x, y = x0 + col * (tw + gap), y0 + row * (th + gap)
        d = 0.25 + i * 0.16
        body.append(f'<rect class="fade" style="--d:{d:.2f}s" x="{x}" y="{y}" '
                    f'width="{tw}" height="{th}" rx="14" fill="{t["tile"]}" '
                    f'stroke="{t["border"]}"/>')
        # real brand logo(s): one big mark, or two side by side
        marks = STACK_LOGOS.get(item["name"], [])
        if len(marks) == 1:
            body.append(logo(marks[0], x + 22, y + 27, 50, theme, d + 0.05))
        elif len(marks) >= 2:
            body.append(logo(marks[0], x + 16, y + 34, 36, theme, d + 0.05))
            body.append(logo(marks[1], x + 58, y + 34, 36, theme, d + 0.12))
        body.append(txt(x + 106, y + 48, item["name"], 22, t["text"], d + 0.1, weight="700"))
        body.append(txt(x + 106, y + 78, item["sub"], 15, t["muted"], d + 0.16))
    return svg_doc(1280, y0 + 2 * th + gap + 36, theme, body, "Tech stack")


def stats_card(cfg, data, theme):
    t = THEMES[theme]
    s = data["stats"]
    items = [("Contributions", "last year", s["contributions_last_year"]),
             ("Public", "repos", s["public_repos"]),
             ("Pull", "requests", s["pull_requests"]),
             ("Issues", "", s["issues"]),
             ("Stars", "earned", s["stars"])]
    body = card_title(t, "stats")
    vmax = max(v for _, _, v in items) or 1
    base_y = 286
    for i, (l1, l2, v) in enumerate(items):
        cx = 84 + i * 114
        d = 0.3 + i * 0.18
        # log-scaled tower of stacked squares (1..5 blocks)
        blocks = 1 + round(4 * math.log10(v + 1) / math.log10(vmax + 1)) if v else 1
        for b in range(blocks):
            lvl = 1 + min(3, b * 4 // max(1, blocks))
            fill = t["scale"][lvl] if v else t["empty"]
            body.append(sq(cx - 17, base_y - (b + 1) * 38 + 4, 34, fill,
                           d + b * 0.09, rx=6))
        body.append(txt(cx, base_y - blocks * 38 - 12, f"{v:,}", 24, t["text"],
                        d + 0.2, weight="700", anchor="middle"))
        body.append(txt(cx, base_y + 28, l1, 16, t["muted"], d + 0.25, anchor="middle"))
        if l2:
            body.append(txt(cx, base_y + 50, l2, 16, t["muted"], d + 0.28, anchor="middle"))
    return svg_doc(630, 360, theme, body, "GitHub stats")


def languages_card(cfg, data, theme):
    t = THEMES[theme]
    langs = data["languages"][:6]
    # largest-remainder allocation of exactly 100 squares
    raw = [l["percent"] for l in langs]
    total = sum(raw) or 1
    exact = [r / total * 100 for r in raw]
    alloc = [int(e) for e in exact]
    for i in sorted(range(len(langs)), key=lambda i: exact[i] - alloc[i], reverse=True):
        if sum(alloc) >= 100:
            break
        alloc[i] += 1
    body = card_title(t, "languages")
    cells = []
    for li, n in enumerate(alloc):
        cells += [li] * n
    cells = (cells + [len(langs) - 1] * 100)[:100]
    for i, li in enumerate(cells):
        gx, gy = i % 10, i // 10
        body.append(sq(40 + gx * 27, 84 + gy * 27, 22,
                       LANG_COLORS.get(langs[li]["name"], t["scale"][3]),
                       0.25 + i * 0.011, rx=4))
    for li, lang in enumerate(langs):
        y = 108 + li * 42
        d = 0.5 + li * 0.15
        mark = LANG_LOGOS.get(lang["name"])
        if mark:
            body.append(logo(mark, 344, y - 19, 22, theme, d))
        else:
            body.append(sq(346, y - 16, 17,
                           LANG_COLORS.get(lang["name"], t["scale"][3]), d, rx=4))
        body.append(txt(376, y, lang["name"], 20, t["text"], d + 0.05, weight="700"))
        pct = f"{lang['percent']:.1f}%" if lang["percent"] >= 0.05 else "<0.1%"
        body.append(txt(594, y, pct, 18, t["muted"], d + 0.1, anchor="end"))
    body.append(txt(344, 108 + len(langs) * 42 + 6, "by code bytes, public repos",
                    14, t["muted"], 1.4))
    return svg_doc(630, 360, theme, body, "Top languages")


def streaks(days):
    longest = cur = 0
    best_end = -1
    run = 0
    for i, d in enumerate(days):
        run = run + 1 if d["count"] > 0 else 0
        if run > longest:
            longest, best_end = run, i
    # current: ending today, or yesterday if today is still empty
    idx = len(days) - 1
    if idx >= 0 and days[idx]["count"] == 0:
        idx -= 1
    while idx >= 0 and days[idx]["count"] > 0:
        cur += 1
        idx -= 1
    best = set(range(best_end - longest + 1, best_end + 1)) if longest else set()
    return cur, longest, best


def streak_card(cfg, data, theme):
    t = THEMES[theme]
    days = data["contributions"][-371:]
    cur, longest, best = streaks(days)
    total = data["stats"]["contributions_last_year"]
    body = card_title(t, "contributions")
    body.append(txt(1244, 52,
                    f"{total:,} last year   ·   current streak {cur}d   ·   longest {longest}d",
                    19, t["text"], 0.3, weight="700", anchor="end"))
    # align to weeks: pad so last day lands in final column
    pad = (7 - len(days) % 7) % 7
    cells = [None] * pad + days
    cols = math.ceil(len(cells) / 7)
    x0, y0, cell, pitch = 64, 96, 16, 20.6
    for i, day in enumerate(cells):
        if day is None:
            continue
        gx, gy = i // 7, i % 7
        real_idx = i - pad
        lvl = min(4, day.get("level", 0))
        fill = t["scale"][lvl]
        delay = 0.2 + gx * 0.02
        if real_idx in best and lvl > 0:
            fill = t["scale"][4]
            delay = 0.9 + (real_idx - min(best)) * 0.03
        body.append(sq(x0 + gx * pitch, y0 + gy * pitch, cell, fill, delay, rx=3.5))
    ly = y0 + 7 * pitch + 34
    body.append(txt(x0, ly, "less", 15, t["muted"], 1.2))
    for i in range(5):
        body.append(sq(x0 + 52 + i * 24, ly - 14, 16, t["scale"][i], 1.25 + i * 0.06, rx=3.5))
    body.append(txt(x0 + 52 + 5 * 24 + 6, ly, "more", 15, t["muted"], 1.55))
    body.append(txt(1244, ly, "brightest run = longest streak", 15, t["muted"],
                    1.6, anchor="end"))
    return svg_doc(1280, int(ly + 34), theme, body, "Contribution calendar and streak")


def project_card(cfg, data, theme, proj, seed):
    t = THEMES[theme]
    info = data.get("projects", {}).get(proj["repo"], {})
    body = []
    rng = random.Random(seed)
    for gy in range(4):
        for gx in range(4):
            if rng.random() > 0.45:
                body.append(sq(500 + gx * 27, 28 + gy * 27, 21,
                               t["scale"][rng.randint(1, 3)],
                               0.2 + (gx + gy) * 0.06, rx=4))
    body.append(txt(36, 62, proj["name"], 32, t["text"], 0.25, weight="700"))
    for i, line in enumerate(wrap_text(proj["desc"], 42)[:2]):
        body.append(txt(36, 102 + i * 28, line, 18, t["muted"], 0.4 + i * 0.12))
    lang = info.get("language") or ""
    meta_y = 182
    if lang:
        body.append(sq(36, meta_y - 15, 16, LANG_COLORS.get(lang, t["scale"][3]), 0.7, rx=4))
        body.append(txt(62, meta_y, lang, 17, t["text"], 0.75))
    body.append(txt(210, meta_y,
                    f"★ {info.get('stars', 0)}   forks {info.get('forks', 0)}",
                    17, t["muted"], 0.85))
    if proj.get("live"):
        body.append(txt(594, meta_y, "live demo →", 17, t["accent"], 0.95,
                        weight="700", anchor="end"))
    return svg_doc(630, 220, theme, body, f"Project {proj['name']}")


def link_card(cfg, data, theme, link):
    t = THEMES[theme]
    body = [sq(24, 24, 62, t["scale"][3], 0.2, rx=14),
            txt(55, 66, link["glyph"], 24, "#FFF9F3", 0.35, weight="700", anchor="middle"),
            txt(104, 52, link["name"], 23, t["text"], 0.4, weight="700"),
            txt(104, 82, link["sub"][:24], 13, t["muted"], 0.5)]
    return svg_doc(310, 110, theme, body, link["name"])


def footer_card(cfg, data, theme):
    t = THEMES[theme]
    body = [txt(36, 58, "$ git push origin main", 22, t["text"], 0.2, weight="700")]
    n = 56
    for i in range(n):
        body.append(sq(36 + i * 21.4, 86, 16, t["scale"][1 + min(3, i * 4 // n)],
                       0.35 + i * 0.03, rx=3.5))
    body.append(txt(36, 152, "done: everything up-to-date", 19, t["accent"], 2.1))
    body.append(txt(1244, 152, "cards auto-update daily via GitHub Actions",
                    16, t["muted"], 2.2, anchor="end"))
    return svg_doc(1280, 190, theme, body, "Footer")


# ---------------------------------------------------------------- fetching
def http_json(url, token=None, payload=None):
    req = urllib.request.Request(url, headers={
        "Accept": "application/vnd.github+json",
        "User-Agent": "profile-squares-builder",
        **({"Authorization": f"Bearer {token}"} if token else {}),
        **({"Content-Type": "application/json"} if payload else {}),
    }, data=json.dumps(payload).encode() if payload else None)
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode())


def fetch_graphql(cfg, data, token):
    user = cfg["username"]
    query = """
    query($login:String!,$cursor:String){
      user(login:$login){
        followers{totalCount}
        pullRequests{totalCount}
        issues{totalCount}
        contributionsCollection{
          contributionCalendar{ totalContributions
            weeks{ contributionDays{ date contributionCount } } } }
        repositories(first:100, after:$cursor, ownerAffiliations:OWNER,
                     privacy:PUBLIC, isFork:false){
          totalCount pageInfo{ hasNextPage endCursor }
          nodes{ name stargazerCount forkCount
                 languages(first:12){ edges{ size node{ name } } } } }
      } }"""
    cursor, repos, head = None, [], None
    for _ in range(4):
        resp = http_json("https://api.github.com/graphql", token,
                         {"query": query, "variables": {"login": user, "cursor": cursor}})
        u = resp["data"]["user"]
        head = u
        repos += u["repositories"]["nodes"]
        page = u["repositories"]["pageInfo"]
        if not page["hasNextPage"]:
            break
        cursor = page["endCursor"]
    cal = head["contributionsCollection"]["contributionCalendar"]
    days = [{"date": d["date"], "count": d["contributionCount"],
             "level": 0 if d["contributionCount"] == 0 else
                      1 if d["contributionCount"] < 5 else
                      2 if d["contributionCount"] < 15 else
                      3 if d["contributionCount"] < 40 else 4}
            for w in cal["weeks"] for d in w["contributionDays"]]
    lang_bytes = {}
    for r in repos:
        for e in (r.get("languages") or {}).get("edges", []):
            lang_bytes[e["node"]["name"]] = lang_bytes.get(e["node"]["name"], 0) + e["size"]
    total_bytes = sum(lang_bytes.values()) or 1
    data["stats"] = {
        "contributions_last_year": cal["totalContributions"],
        "public_repos": head["repositories"]["totalCount"],
        "pull_requests": head["pullRequests"]["totalCount"],
        "issues": head["issues"]["totalCount"],
        "stars": sum(r["stargazerCount"] for r in repos),
        "followers": head["followers"]["totalCount"],
    }
    data["languages"] = [{"name": k, "percent": round(v / total_bytes * 100, 2)}
                         for k, v in sorted(lang_bytes.items(),
                                            key=lambda kv: -kv[1])[:6]]
    by_name = {r["name"]: r for r in repos}
    for proj in cfg["projects"]:
        r = by_name.get(proj["repo"])
        if r:
            langs = (r.get("languages") or {}).get("edges", [])
            data.setdefault("projects", {})[proj["repo"]] = {
                "stars": r["stargazerCount"], "forks": r["forkCount"],
                "language": langs[0]["node"]["name"] if langs else ""}
    data["contributions"] = days
    data["source"] = "GitHub GraphQL (Actions token)"
    return True


def fetch_rest(cfg, data, token):
    """Best-effort refresh without GraphQL. Each section merges only on full
    success, so partial/rate-limited responses never corrupt the cache."""
    user = cfg["username"]
    changed = []
    try:
        u = http_json(f"https://api.github.com/users/{user}", token)
        data["stats"]["public_repos"] = u["public_repos"]
        data["stats"]["followers"] = u["followers"]
        changed.append("profile")
    except Exception as e:
        print(f"fetch: profile skipped ({e})")
    try:
        repos, page = [], 1
        while True:
            batch = http_json(
                f"https://api.github.com/users/{user}/repos"
                f"?per_page=100&type=owner&page={page}", token)
            repos += batch
            if len(batch) < 100:
                break
            page += 1
        own = [r for r in repos if not r["fork"]]
        data["stats"]["stars"] = sum(r["stargazers_count"] for r in own)
        by_name = {r["name"]: r for r in own}
        for proj in cfg["projects"]:
            r = by_name.get(proj["repo"])
            if r:
                data.setdefault("projects", {})[proj["repo"]] = {
                    "stars": r["stargazers_count"], "forks": r["forks_count"],
                    "language": r.get("language") or ""}
        changed.append("repos")
    except Exception as e:
        print(f"fetch: repos skipped ({e})")
    for key, q in (("pull_requests", "type:pr"), ("issues", "type:issue")):
        try:
            r = http_json(f"https://api.github.com/search/issues"
                          f"?q=author:{user}+{q}&per_page=1", token)
            data["stats"][key] = r["total_count"]
            changed.append(key)
        except Exception as e:
            print(f"fetch: {key} skipped ({e})")
    try:
        r = http_json(f"https://github-contributions-api.jogruber.de/v4/{user}?y=last")
        data["contributions"] = r["contributions"]
        data["stats"]["contributions_last_year"] = r["total"]["lastYear"]
        changed.append("contributions")
    except Exception as e:
        print(f"fetch: contributions skipped ({e})")
    if changed:
        data["source"] = "GitHub REST/search + contributions API: " + ",".join(changed)
    return bool(changed)


def fetch(cfg, data):
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    ok = False
    if token:
        try:
            ok = fetch_graphql(cfg, data, token)
        except Exception as e:
            print(f"fetch: GraphQL failed ({e}), trying REST")
    if not ok:
        ok = fetch_rest(cfg, data, token)
    if ok:
        data["fetched_at"] = datetime.date.today().isoformat()
    return ok


# ---------------------------------------------------------------- rendering
def picture(name, alt, width="100%"):
    base = "https://raw.githubusercontent.com/abhiramunni/abhiramunni/main/assets"
    return (f'<picture><source media="(prefers-color-scheme: dark)" '
            f'srcset="{base}/{name}-dark.svg">'
            f'<img width="{width}" src="{base}/{name}-light.svg" alt="{esc(alt)}"></picture>')


def render(cfg, data):
    ASSETS.mkdir(exist_ok=True)
    cards = {
        "header": lambda th: header_card(cfg, data, th),
        "about": lambda th: about_card(cfg, data, th),
        "stack": lambda th: stack_card(cfg, data, th),
        "stats": lambda th: stats_card(cfg, data, th),
        "languages": lambda th: languages_card(cfg, data, th),
        "streak": lambda th: streak_card(cfg, data, th),
        "footer": lambda th: footer_card(cfg, data, th),
    }
    for i, proj in enumerate(cfg["projects"]):
        cards[f"project-{proj['repo'].lower()}"] = (
            lambda th, p=proj, s=i * 13 + 5: project_card(cfg, data, th, p, s))
    for link in cfg["links"]:
        slug = link["name"].lower().replace(" ", "-")
        cards[f"link-{slug}"] = lambda th, l=link: link_card(cfg, data, th, l)
    for name, fn in cards.items():
        for theme in ("dark", "light"):
            (ASSETS / f"{name}-{theme}.svg").write_text(fn(theme), encoding="utf-8")
    # README
    proj_pics = []
    for proj in cfg["projects"]:
        pic = picture(f"project-{proj['repo'].lower()}",
                      f"{proj['name']} project", "49%")
        proj_pics.append(f'<a href="https://github.com/{cfg["username"]}/{proj["repo"]}">{pic}</a>')
    link_pics = [f'<a href="{l["url"]}">{picture("link-" + l["name"].lower().replace(" ", "-"), l["name"], "23%")}</a>'
                 for l in cfg["links"]]
    readme = f"""<!-- Squares profile README for @{cfg['username']} — generated by profile/build.py.
     Edit profile/config.json, then run: python3 profile/build.py
     Cards auto-refresh daily via .github/workflows/profile-cards.yml -->

{picture("header", cfg["display_name"] + " - " + cfg["tagline"])}

{picture("about", "About me")}

{picture("stack", "Tech stack")}

<p align="center">{picture("stats", "GitHub stats", "49%")} {picture("languages", "Top languages", "49%")}</p>

{picture("streak", "Contribution calendar and streak")}

<p align="center">{proj_pics[0]} {proj_pics[1]}</p>
<p align="center">{proj_pics[2]} {proj_pics[3]}</p>

<p align="center">{' '.join(link_pics)}</p>

{picture("footer", "git push origin main - everything up-to-date")}
"""
    (ROOT / "README.md").write_text(readme, encoding="utf-8")
    # local preview (gitignored)
    rows = "".join(
        f'<h3>{name}</h3><div style="background:#140A0B;padding:12px">'
        f'<img src="assets/{name}-dark.svg" style="width:100%"></div>'
        f'<div style="background:#FBF3EC;padding:12px">'
        f'<img src="assets/{name}-light.svg" style="width:100%"></div>'
        for name in cards)
    (ROOT / "preview.html").write_text(
        f"<!doctype html><meta charset=utf-8><title>profile preview</title>"
        f"<body style='font-family:monospace;max-width:1100px;margin:auto'>{rows}",
        encoding="utf-8")
    return sorted(cards)


def main():
    cfg = json.loads((PROFILE / "config.json").read_text(encoding="utf-8"))
    data = json.loads((PROFILE / "data.json").read_text(encoding="utf-8"))
    if "--no-fetch" not in sys.argv:
        if fetch(cfg, data):
            (PROFILE / "data.json").write_text(
                json.dumps(data, indent=1), encoding="utf-8")
            print(f"fetch ok ({data['source']}), fetched_at={data['fetched_at']}")
        else:
            print("fetch failed entirely; rendering from cached data.json")
    names = render(cfg, data)
    print(f"rendered {len(names)} cards x2 themes: {', '.join(names)}")
    print("stats:", data["stats"])
    print("languages:", data["languages"])


if __name__ == "__main__":
    main()
