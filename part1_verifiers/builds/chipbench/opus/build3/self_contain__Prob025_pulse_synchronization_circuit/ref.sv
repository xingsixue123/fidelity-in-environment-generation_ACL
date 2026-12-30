// Reference model: pulse synchronizer. Each clk_fast edge with data_in=1 toggles a flag; the flag
// passes through three clk_slow flip-flops and data_out = q2 ^ q3, i.e. data_out is 1 from the
// second until the third rising clk_slow edge after the clk_fast edge sampling data_in=1.
// Async active-low reset (data_out = 0 while rst_n is low).
module RefModule (
    input  clk_fast,
    input  clk_slow,
    input  rst_n,
    input  data_in,
    output data_out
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
