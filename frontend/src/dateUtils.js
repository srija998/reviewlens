function pad2(n) {
  return String(n).padStart(2, "0");
}

export function periodYear(periodStart) {
  return new Date(periodStart).getFullYear();
}

export function periodMonth(periodStart) {
  return new Date(periodStart).getMonth() + 1;
}

export function yearRange(year) {
  return { date_from: `${year}-01-01T00:00:00`, date_to: `${year}-12-31T23:59:59` };
}

export function monthRange(year, month) {
  const lastDay = new Date(Date.UTC(year, month, 0)).getUTCDate();
  return {
    date_from: `${year}-${pad2(month)}-01T00:00:00`,
    date_to: `${year}-${pad2(month)}-${pad2(lastDay)}T23:59:59`,
  };
}

export function dayRange(periodStart) {
  const day = periodStart.slice(0, 10);
  return { date_from: `${day}T00:00:00`, date_to: `${day}T23:59:59` };
}

export function weekRange(periodStart) {
  const end = new Date(periodStart);
  end.setDate(end.getDate() + 6);
  return {
    date_from: dayRange(periodStart).date_from,
    date_to: `${end.getFullYear()}-${pad2(end.getMonth() + 1)}-${pad2(end.getDate())}T23:59:59`,
  };
}
