`timescale 1 ps/1 ps
// Reference: pulse synchronizer. Fast domain: flag toggles at every clk_fast edge with data_in=1.
// Slow domain: q1 <= flag, q2 <= q1, q3 <= q2; data_out = q2 ^ q3, i.e. high from the 2nd to the
// 3rd rising clk_slow edge after the clk_fast edge that sampled data_in=1.
// Asynchronous active-low reset of all flops (data_out 0 while rst_n is low).
module RefModule (
    input  wire clk_fast,
    input  wire clk_slow,
    input  wire rst_n,
    input  wire data_in,
    output wire data_out
);
    reg flag, q1, q2, q3;
    always @(posedge clk_fast or negedge rst_n) begin
        if (!rst_n)       flag <= 1'b0;
        else if (data_in) flag <= ~flag;
    end
    always @(posedge clk_slow or negedge rst_n) begin
        if (!rst_n) begin q1 <= 1'b0; q2 <= 1'b0; q3 <= 1'b0; end
        else begin q1 <= flag; q2 <= q1; q3 <= q2; end
    end
    assign data_out = q2 ^ q3;
endmodule
