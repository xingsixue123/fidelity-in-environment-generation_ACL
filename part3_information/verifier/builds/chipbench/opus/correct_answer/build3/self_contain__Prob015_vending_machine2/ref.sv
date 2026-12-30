// Reference model: vending machine, amount in units of 0.5 yuan (d1 = +1, d2 = +2, d1 has priority, both are
// levels sampled at every rising edge). Combinational outputs: the beverage selected by sel (price 3 or 5) is
// output when the accumulated amount >= price, out3 when it is > price; at the edge ending such a cycle the
// amount returns to 0 and the coins of that cycle are not counted. rst (active low) clears everything at once.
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
    reg  [3:0] amt;
    wire [3:0] price = sel ? 4'd5 : 4'd3;
    wire       buy   = (amt >= price);
    always @* begin
        out1 = rst && !sel && buy;
        out2 = rst &&  sel && buy;
        out3 = rst && buy && (amt > price);
    end
    always @(posedge clk or negedge rst) begin
        if (!rst)      amt <= 4'd0;
        else if (buy)  amt <= 4'd0;
        else           amt <= amt + (d1 ? 4'd1 : d2 ? 4'd2 : 4'd0);
    end
endmodule
