import { LAND } from "./land";
import type { Drawing } from "./play";

const TURN = 6.2832;
const rad = (degrees: number) => (degrees / 360) * TURN;

/** Chat: lines of dots that swing slowly, like a voice */
function waves(): Drawing {
  return ({ c, width, height, time, ink, spark }) => {
    const lines = 7;
    const top = height * 0.64; // below the example questions
    c.fillStyle = ink;
    for (let line = 0; line < lines; line++) {
      c.globalAlpha = 0.5 - line * 0.055;
      c.beginPath();
      for (let x = 0; x < width + 14; x += 14) {
        const swing = Math.sin(x * 0.0052 + time * 0.32 + line * 0.55) * 34 + Math.sin(x * 0.0117 - time * 0.21 + line * 0.3) * 13;
        const y = top + line * 26 + swing;
        const size = 1.1 + 0.6 * Math.sin(x * 0.009 + time * 0.5 + line);
        c.moveTo(x + size, y);
        c.arc(x, y, Math.max(size, 0.5), 0, TURN);
      }
      c.fill();
    }
    // One word on its way
    const x = (time * 46 + width * 0.6) % (width + 80);
    c.globalAlpha = 0.9;
    c.fillStyle = spark;
    c.beginPath();
    c.arc(x, top + 52 + Math.sin(x * 0.0052 + time * 0.32 + 1.1) * 34 + Math.sin(x * 0.0117 - time * 0.21 + 0.6) * 13, 3, 0, TURN);
    c.fill();
  };
}

/** Calculator: receipts that come slowly out of the printer. Lines, but no numbers. */
function receipts(): Drawing {
  const rolls = [
    { x: 0.56, wide: 118, speed: 9, from: 0 }, { x: 0.7, wide: 150, speed: 6, from: 210 }, { x: 0.87, wide: 128, speed: 11, from: 90 },
  ];
  return ({ c, width, height, time, ink, spark }) => {
    const small = width < 768;
    c.lineWidth = 1.4;
    for (const [n, { x: place, wide, speed, from }] of rolls.entries()) {
      if (small && n === 0) continue;
      const long = 300 + n * 40;
      const gap = 56;
      const x = Math.round((small ? place - 0.12 : place) * width);
      for (let top = ((time * speed + from) % (long + gap)) - long - gap; top < height; top += long + gap) {
        const low = top + long;
        c.strokeStyle = ink;
        c.globalAlpha = 0.5;
        c.beginPath();
        const teeth = Math.round(wide / 12);
        const tooth = wide / teeth;
        c.moveTo(x, top);
        for (let i = 0; i < teeth; i++) {
          c.lineTo(x + (i + 0.5) * tooth, top + 6);
          c.lineTo(x + (i + 1) * tooth, top);
        }
        c.lineTo(x + wide, low);
        for (let i = teeth; i > 0; i--) {
          c.lineTo(x + (i - 0.5) * tooth, low + 6);
          c.lineTo(x + (i - 1) * tooth, low);
        }
        c.closePath();
        c.stroke();
        c.fillStyle = ink;
        for (let row = 0; row < Math.floor((long - 50) / 24); row++) {
          const y = top + 30 + row * 24;
          const label = 22 + ((row * 37 + n * 13) % 30);
          const amount = 16 + ((row * 23 + n * 7) % 16);
          c.globalAlpha = 0.34;
          c.fillRect(x + 14, y, label, 4);
          c.fillRect(x + wide - 14 - amount, y, amount, 4);
          c.beginPath();
          for (let dot = x + 14 + label + 7; dot < x + wide - 14 - amount - 4; dot += 6) c.rect(dot, y + 2, 1.5, 1.5);
          c.fill();
        }
        c.fillStyle = spark;
        c.globalAlpha = 0.85;
        c.beginPath();
        c.arc(x + wide - 20, top + 30 + 24 * ((n * 3 + 4) % 9) + 2, 4, 0, TURN);
        c.fill();
      }
    }
  };
}

/** International: the globe in dots, with payments on their way from Pakistan */
function globe(): Drawing {
  const land = LAND.trim().split("\n").flatMap((line) => {
    const [north, easts] = line.split(":");
    const up = rad(Number(north));
    return easts.split(",").map((east) => ({ y: Math.sin(up), flat: Math.cos(up), east: rad(Number(east)) }));
  });
  const point = (north: number, east: number) => [Math.cos(rad(north)) * Math.sin(rad(east)), Math.sin(rad(north)), Math.cos(rad(north)) * Math.cos(rad(east))];
  const home = point(30, 69);
  const ways = [[51.5, 0], [25, 55], [1.3, 103.8], [41, 29], [-33.9, 151], [40.7, -74], [35.7, 139.7]].map(([north, east]) => {
    const to = point(north, east);
    const angle = Math.acos(home.reduce((sum, value, i) => sum + value * to[i], 0));
    return Array.from({ length: 41 }, (_, i) => {
      const part = i / 40;
      const lift = 1 + 0.22 * Math.sin(part * Math.PI) * Math.min(angle, 1.4);
      return home.map((value, k) => ((Math.sin((1 - part) * angle) * value + Math.sin(part * angle) * to[k]) / Math.sin(angle)) * lift);
    });
  });
  const tilt = rad(22);

  return ({ c, width, height, time, ink, spark }) => {
    const small = width < 768;
    const radius = small ? 150 : Math.min(height * 0.46, 235);
    const middle = { x: small ? width - 70 : Math.min(width / 2 + 330, width - radius - 24), y: small ? 170 : height * 0.5 };
    const turn = rad(58 + 42 * Math.sin(time * 0.09)); // Pakistan stays on this side
    const place = ([x, y, z]: number[]) => {
      const [side, front] = [x * Math.cos(turn) - z * Math.sin(turn), x * Math.sin(turn) + z * Math.cos(turn)];
      return { x: middle.x + side * radius, y: middle.y - (y * Math.cos(tilt) - front * Math.sin(tilt)) * radius, front: y * Math.sin(tilt) + front * Math.cos(tilt) };
    };
    c.strokeStyle = ink;
    c.lineWidth = 1;
    c.globalAlpha = 0.28;
    c.beginPath();
    c.arc(middle.x, middle.y, radius + 5, 0, TURN);
    c.stroke();
    c.fillStyle = ink;
    for (const near of [false, true]) {
      c.globalAlpha = near ? 0.72 : 0.36;
      c.beginPath();
      for (const { y, flat, east } of land) {
        const at = place([flat * Math.sin(east), y, flat * Math.cos(east)]);
        if (at.front < 0.04 || at.front > 0.45 !== near) continue;
        const size = near ? 1.75 : 1.25;
        c.moveTo(at.x + size, at.y);
        c.arc(at.x, at.y, size, 0, TURN);
      }
      c.fill();
    }
    for (const [n, way] of ways.entries()) {
      const spots = way.map(place);
      c.fillStyle = ink;
      c.globalAlpha = 0.75;
      c.beginPath();
      for (const at of spots) if (at.front > 0) c.rect(at.x - 0.7, at.y - 0.7, 1.4, 1.4);
      c.fill();
      const at = spots[Math.floor((((time * 0.11 + n * 0.37) % 1) * 1.3) * 40)]; // a short rest before the next one
      if (at && at.front > 0) {
        c.fillStyle = spark;
        c.globalAlpha = 0.95;
        c.beginPath();
        c.arc(at.x, at.y, 3, 0, TURN);
        c.fill();
      }
    }
  };
}

/** About: the documents behind the answers, one behind the other, moving a little */
function sheets(): Drawing {
  return ({ c, width, height, time, ink, spark }) => {
    const small = width < 768;
    const [wide, high] = small ? [120, 160] : [190, 256];
    for (let n = 5; n >= 0; n--) {
      const x = small ? width - 90 - n * 26 : Math.min(width / 2 + 400, width - 170) - n * 44;
      const y = height * (small ? 0.28 : 0.5) + Math.sin(time * 0.35 + n * 0.9) * 9;
      c.save();
      c.translate(x, y);
      c.rotate(rad(9 - n * 4.5) + Math.sin(time * 0.24 + n * 0.7) * 0.022);
      // Each sheet covers the one behind it
      c.globalCompositeOperation = "destination-out";
      c.fillRect(-wide / 2, -high / 2, wide, high);
      c.globalCompositeOperation = "source-over";
      c.strokeStyle = ink;
      c.lineWidth = 1.4;
      c.globalAlpha = 0.6 - n * 0.06;
      c.strokeRect(-wide / 2, -high / 2, wide, high);
      c.fillStyle = ink;
      c.globalAlpha = 0.36 - n * 0.035;
      c.fillRect(-wide / 2 + 16, -high / 2 + 18, wide * 0.45, 7);
      for (let row = 0; row < (small ? 7 : 11); row++) c.fillRect(-wide / 2 + 16, -high / 2 + 42 + row * 17, wide - 32 - ((row * 29 + n * 17) % 46), 3);
      // A light looks for the line in the first document
      if (n === 0) {
        const row = Math.floor(time * 0.45) % (small ? 7 : 11);
        c.fillStyle = spark;
        c.globalAlpha = 0.9;
        c.fillRect(-wide / 2 + 6, -high / 2 + 40 + row * 17, 4, 7);
      }
      c.restore();
    }
  };
}

export const DRAWINGS = { waves, receipts, globe, sheets };
export type DrawingName = keyof typeof DRAWINGS;
