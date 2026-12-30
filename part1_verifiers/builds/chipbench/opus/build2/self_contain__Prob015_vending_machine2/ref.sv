`timescale 1 ps/1 ps
// Reference: vending machine. amount (in 0.5 yuan units) is a register: each cycle d1 adds 1
// (0.5 yuan), else d2 adds 2 (1 yuan). Outputs are combinational from amount and the current sel:
// sel=0: out1 = amount>=3, sel=1: out2 = amount>=5, out3 = amount > price of the selected drink.
// At the rising edge ending a dispensing cycle amount returns to 0 (coins of that cycle lost).
// rst: asynchronous active low, amount and outputs 0 immediately.
module RefModule (
    input  wire clk,
    input  wire rst,
    input  wire d1,
    input  wire d2,
    input  wire sel,
    output reg  out1,
    output reg  out2,
    output reg  out3
);
    reg  [2:0] amount;
    wire [2:0] price    = sel ? 3'd5 : 3'd3;
    wire       dispense = (amount >= price);

    always @(posedge clk or negedge rst) begin
        if (!rst)          amount <= 3'd0;
        else if (dispense) amount <= 3'd0;
        else if (d1)       amount <= amount + 3'd1;
        else if (d2)       amount <= amount + 3'd2;
    end

    always @* begin
        out1 = rst && !sel && dispense;
        out2 = rst &&  sel && dispense;
        out3 = rst && dispense && (amount > price);
    end
endmodule
