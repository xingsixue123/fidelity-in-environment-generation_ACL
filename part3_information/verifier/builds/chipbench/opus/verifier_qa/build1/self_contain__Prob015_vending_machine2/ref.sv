// Reference: vending machine. amount in units of 0.5 yuan; d1 (+1) and d2 (+2) are levels sampled
// at rising edges (d1 wins if both). Outputs are combinational from the amount and sel: the selected
// beverage is given when amount >= price (3 or 5), out3 when amount > price. The edge ending a
// dispensing cycle clears the amount and ignores the coins of that cycle. Async active-low reset.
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
    reg [2:0] amt;
    wire give1 = !sel && (amt >= 3'd3);
    wire give2 =  sel && (amt >= 3'd5);
    always @(posedge clk or negedge rst) begin
        if (!rst)               amt <= 3'd0;
        else if (give1 || give2) amt <= 3'd0;
        else if (d1)            amt <= amt + 3'd1;
        else if (d2)            amt <= amt + 3'd2;
    end
    always @(*) begin
        out1 = rst && give1;
        out2 = rst && give2;
        out3 = rst && ((give1 && amt > 3'd3) || (give2 && amt > 3'd5));
    end
endmodule
