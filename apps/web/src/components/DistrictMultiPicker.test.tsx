// @vitest-environment jsdom
import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import { DistrictMultiPicker } from "./DistrictMultiPicker";

afterEach(() => {
  cleanup();
});

describe("DistrictMultiPicker", () => {
  it("disables the input and shows a hint when no city is selected", () => {
    render(
      <DistrictMultiPicker
        cityId={null}
        districts={[]}
        districtsLoading={false}
        alreadyAdded={new Set()}
        onPick={vi.fn()}
      />,
    );
    const input = screen.getByRole("combobox") as HTMLInputElement;
    expect(input.disabled).toBe(true);
    expect(input.getAttribute("placeholder")).toBe("اول یک شهر انتخاب کنید");
  });

  it("filters suggestions as you type and calls onPick immediately on click", async () => {
    const onPick = vi.fn();
    const user = userEvent.setup();
    render(
      <DistrictMultiPicker
        cityId={7}
        districts={["هاشمیه", "هنرستان", "قاسم‌آباد"]}
        districtsLoading={false}
        alreadyAdded={new Set()}
        onPick={onPick}
      />,
    );

    const input = screen.getByRole("combobox") as HTMLInputElement;
    await user.click(input);
    await user.type(input, "هاش");

    const option = await screen.findByRole("option", { name: /هاشمیه/ });
    await user.click(option);

    expect(onPick).toHaveBeenCalledWith("هاشمیه");
    expect(input.value).toBe("");
  });

  it("marks an already-added district as disabled and does not call onPick for it", async () => {
    const onPick = vi.fn();
    const user = userEvent.setup();
    render(
      <DistrictMultiPicker
        cityId={7}
        districts={["هاشمیه"]}
        districtsLoading={false}
        alreadyAdded={new Set(["هاشمیه"])}
        onPick={onPick}
      />,
    );

    await user.click(screen.getByRole("combobox"));
    const option = (await screen.findByRole("option", { name: /هاشمیه/ })) as HTMLButtonElement;
    expect(option.disabled).toBe(true);
    await user.click(option);
    expect(onPick).not.toHaveBeenCalled();
  });

  it("shows the include/exclude toggle by default and calls onModeChange", async () => {
    const onModeChange = vi.fn();
    const user = userEvent.setup();
    render(
      <DistrictMultiPicker
        cityId={7}
        districts={[]}
        districtsLoading={false}
        alreadyAdded={new Set()}
        onPick={vi.fn()}
        mode="include"
        onModeChange={onModeChange}
      />,
    );

    await user.click(screen.getByRole("button", { name: /Exclude/ }));
    expect(onModeChange).toHaveBeenCalledWith("exclude");
  });

  it("hides the toggle when showModeToggle is false", () => {
    render(
      <DistrictMultiPicker
        cityId={7}
        districts={[]}
        districtsLoading={false}
        alreadyAdded={new Set()}
        onPick={vi.fn()}
        showModeToggle={false}
      />,
    );
    expect(screen.queryByRole("button", { name: /Include|Exclude/ })).toBeNull();
  });
});