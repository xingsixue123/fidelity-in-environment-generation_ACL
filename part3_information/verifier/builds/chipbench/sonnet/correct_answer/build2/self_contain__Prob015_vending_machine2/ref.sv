// Reference model of the vending machine.
// amt = money accumulated at earlier rising edges, in units of 0.5 yuan.
// Outputs are a Moore/combinational function of (amt, sel) and are forced to 0 while rst is low.
// Coins are levels: d1 adds 0.5, else d2 adds 1.0 (d1 has priority). In a cycle where
// amt >= price(sel) the beverage (and change if amt > price) is output and the amount
// returns to zero at the edge ending that cycle (coins of that cycle are ignored).
module RefModule (
    input  clk,
    input  rst,
    input  d1,
    input  d2,
    input  sel,
    output reg out1,
    output reg out2,
    output reg out3
);
    reg  [3:0] amt;
    wire [3:0] price = sel ? 4'd5 : 4'd3;
    wire       ok    = (amt >= price);

    always @* begin
        out1 = rst & ok & ~sel;
        out2 = rst & ok &  sel;
        out3 = rst & ok & (amt > price);
    end

    always @(posedge clk or negedge rst) begin
        if (!rst)      amt <= 4'd0;
        else if (ok)   amt <= 4'd0;
        else if (d1)   amt <= amt + 4'd1;
        else if (d2)   amt <= amt + 4'd2;
    end
endmodule
