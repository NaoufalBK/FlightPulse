// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import Insights from "./Insights";
import type { GoldReport } from "./types";

afterEach(cleanup);

const report: GoldReport = {
  metrics: {
    flights: 3, aircraft: 2, daily_average: 1.5, peak_date: "2020-04-01", peak_flights: 2,
    median_minutes: null, p90_minutes: null, valid_durations: 0,
    airports: 1, movements: 3, routes: 0, routed_flights: 0,
    missing_endpoint: 3, same_airport: 0, route_coverage_pct: 0, top10_route_pct: null,
  },
  daily: [
    { date: "2020-04-01", flights: 2, aircraft: 2, change_pct: null },
    { date: "2020-04-02", flights: 1, aircraft: 1, change_pct: -50 },
  ],
  airports: [{ airport: "K1A2", arrivals: 2, departures: 1, movements: 3, net_arrivals: 1 }],
  routes: [],
  forecast: null,
};

test("daily selection and airport drill-down work with incomplete history", () => {
  const openAirport = vi.fn();
  render(<Insights report={report} openAirport={openAirport} />);
  expect(screen.getByText(/28 consecutive days/)).toBeTruthy();
  const bar = screen.getByRole("button", { name: /2 Apr,/ });
  fireEvent.click(bar);
  expect(bar.getAttribute("aria-pressed")).toBe("true");
  expect(screen.getByText("-50.0% vs prior day")).toBeTruthy();
  fireEvent.click(screen.getByRole("button", { name: "K1A2" }));
  expect(openAirport).toHaveBeenCalledWith("K1A2");
});

test("shows the lower-error method even when the baseline wins", () => {
  const forecast = {
    date: "2020-05-01", ridge: 11, weekly: 12, ridge_mae: 2, weekly_mae: 1,
    backtest: [{ date: "2020-04-30", actual: 10, ridge: 8, weekly: 9 }],
  };
  render(<Insights report={{ ...report, forecast }} openAirport={vi.fn()} />);
  expect(screen.getByText(/same weekday last week had lower/)).toBeTruthy();
  expect(screen.getByText("30 Apr")).toBeTruthy();
});
