`timescale 1ns/1ps
`default_nettype wire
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
    // amount in units of 0.5 yuan: beverage 1 costs 3 units (1.5 yuan), beverage 2 costs 5 units (2.5 yuan)
    reg [3:0] amt;

    // outputs: combinational in the registered amount and the CURRENT sel; all 0 while rst is low (active low, asynchronous)
    always @(*) begin
        out1 = 1'b0; out2 = 1'b0; out3 = 1'b0;
        if (rst) begin
            if (!sel) begin
                out1 = (amt >= 4'd3);
                out3 = (amt >  4'd3);          // one 0.5 yuan coin back, whatever the excess
            end else begin
                out2 = (amt >= 4'd5);
                out3 = (amt >  4'd5);
            end
        end
    end

    always @(posedge clk or negedge rst) begin
        if (!rst)
            amt <= 4'd0;
        else if (sel ? (amt >= 4'd5) : (amt >= 4'd3))
            amt <= 4'd0;                       // vending cycle: amount cleared, coins presented in this cycle are not counted
        else if (d1)
            amt <= amt + 4'd1;                 // level signals, every cycle d1 is high adds 0.5 yuan; d1 wins over d2
        else if (d2)
            amt <= amt + 4'd2;                 // every cycle d2 is high adds 1 yuan
    end
endmodule
