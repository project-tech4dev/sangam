import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { Footer } from "@/components/layout/Footer";
import { NavBar } from "@/components/layout/NavBar";
import { navigation } from "@/tests/setup";

// The real button reaches Supabase; the nav only needs it to render.
vi.mock("@/features/auth/sign-in-button", () => ({ SignInButton: () => <button type="button">Sign in</button> }));

const current = () => [...document.querySelectorAll('[aria-current="page"]')].map((a) => a.textContent?.trim());

describe("NavBar", () => {
  it("marks the section the path belongs to, old paths included", () => {
    for (const [path, label] of [["/ask", "Ask Sangam"], ["/funders/tata", "Registry"], ["/taxonomy", "Resources"]]) {
      navigation.pathname = path;
      const { unmount } = render(<NavBar />);
      expect(current()).toEqual([label]);
      unmount();
    }
    navigation.pathname = "/";
    render(<NavBar />);
    expect(current()).toEqual([]);
  });

  it("opens the phone menu and closes it when a link is followed", async () => {
    navigation.pathname = "/registry";
    render(<NavBar />);
    const toggle = screen.getByRole("button", { name: "Open menu" });
    expect(toggle).toHaveAttribute("aria-expanded", "false");
    await userEvent.click(toggle);
    expect(screen.getByRole("button", { name: "Close menu" })).toHaveAttribute("aria-expanded", "true");
    const menuLinks = document.getElementById("nav-menu")!.querySelectorAll("a");
    expect([...menuLinks].map((a) => a.textContent)).toEqual(["Registry", "Ask Sangam", "How Sangam works", "Articles"]);
    await userEvent.click(menuLinks[1]);
    expect(document.getElementById("nav-menu")).toBeNull();
  });

  it("Resources is a menu of its two pages, marking the one you are on", async () => {
    navigation.pathname = "/resources/articles";
    render(<NavBar />);
    const button = screen.getAllByRole("button", { name: "Resources" })[0];
    expect(button).toHaveAttribute("aria-expanded", "false");
    await userEvent.click(button);
    const items = document.getElementById("nav-dd-resources")!.querySelectorAll("a");
    expect([...items].map((a) => a.getAttribute("href"))).toEqual(["/resources/methodology", "/resources/articles"]);
    expect(items[1]).toHaveAttribute("aria-current", "page");
    expect(items[0]).not.toHaveAttribute("aria-current");
    await userEvent.keyboard("{Escape}");
    expect(document.getElementById("nav-dd-resources")).toBeNull();
    expect(button).toHaveFocus();
    expect(button).not.toHaveAttribute("aria-controls");
  });

  it("Resources closes when focus moves on past it", async () => {
    navigation.pathname = "/";
    render(<NavBar />);
    await userEvent.click(screen.getAllByRole("button", { name: "Resources" })[0]);
    await userEvent.tab();
    await userEvent.tab();
    await userEvent.tab();
    expect(document.getElementById("nav-dd-resources")).toBeNull();
  });
});

it("Footer links to the terms, the repo and the wiki", () => {
  render(<Footer />);
  expect(screen.getByRole("link", { name: "Terms & Privacy" })).toHaveAttribute("href", "/terms");
  for (const [name, href] of [["GitHub", "https://github.com/project-tech4dev/sangam"], ["OpenWiki", "https://wiki.asksangam.org"]]) {
    const link = screen.getByRole("link", { name });
    expect(link).toHaveAttribute("href", href);
    expect(link).toHaveAttribute("target", "_blank");
    expect(link).toHaveAttribute("rel", "noopener noreferrer");
  }
});
