// Reference model: vending machine, amounts counted in units of 0.5 yuan.
//  - rst is active-low and asynchronous: amount and out1..3 are 0 while rst is low.
//  - d1 (+0.5) / d2 (+1.0) are level signals sampled at each rising clk edge (d1 has priority).
//  - Beverage 1 costs 3 units, beverage 2 costs 5 units.
//  - Outputs are combinational in (amount, sel): selected beverage output is 1 when amount >= price,
//    out3 is 1 when amount > price.  At the clock edge ending a vending cycle the amount returns to 0
//    and coins presented in that cycle are ignored.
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
    reg [3:0] amt;
    wire [3:0] price = sel ? 4'd5 : 4'd3;
    wire       ready = (amt >= price);
    wire       excess = (amt > price);

    always @(posedge clk or negedge rst) begin
        if (!rst)
            amt <= 4'd0;
        else if (ready)
            amt <= 4'd0;
        else if (d1)
            amt <= amt + 4'd1;
        else if (d2)
            amt <= amt + 4'd2;
    end

    always @(*) begin
        if (rst === 1'b0) begin
            out1 = 1'b0; out2 = 1'b0; out3 = 1'b0;
        end else begin
            out1 = ~sel & ready;
            out2 =  sel & ready;
            out3 = excess;
        end
    end
endmodule
