`timescale 1 ps/1 ps
`default_nettype wire

// Reference model: vending machine, amounts in units of 0.5 yuan.
//  - every edge in which d1 is high adds 1 unit, else d2 adds 2 units (levels, d1 has priority)
//  - outputs are combinational: the beverage selected by sel (price 3 or 5 units) is given when
//    the accumulated amount >= price, out3 (one 0.5 coin) when amount > price; at the edge ending
//    such a cycle the amount returns to 0 and that cycle's coins are not counted
//  - rst (active low) clears the amount and the outputs immediately
module RefModule (
    input      clk,
    input      rst,
    input      d1,
    input      d2,
    input      sel,
    output reg out1,
    output reg out2,
    output reg out3
);
    reg  [3:0] amount;
    wire [3:0] price = sel ? 4'd5 : 4'd3;
    wire       buy   = (amount >= price);
    always @(*) begin
        out1 = rst && buy && !sel;
        out2 = rst && buy &&  sel;
        out3 = rst && buy && (amount > price);
    end
    always @(posedge clk or negedge rst) begin
        if (!rst)      amount <= 4'd0;
        else if (buy)  amount <= 4'd0;
        else if (d1)   amount <= amount + 4'd1;
        else if (d2)   amount <= amount + 4'd2;
    end
endmodule
