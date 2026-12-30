// Reference: pulse synchronizer (toggle flag in fast domain, 2-FF synchronizer + edge detect in slow domain).
// Every clk_fast rising edge with data_in=1 toggles q_fast. Slow domain samples it on clk_slow (b0, b1), q_slow is the delayed
// copy; data_out = b1 ^ q_slow is high from the 2nd to the 3rd clk_slow rising edge after the sampling fast edge.
// Async active-low reset clears everything (data_out = 0 while rst_n low).
module RefModule (
    input  clk_fast,
    input  clk_slow,
    input  rst_n,
    input  data_in,
    output data_out
);
    reg q_fast, b0, b1, q_slow;
    always @(posedge clk_fast or negedge rst_n) begin
        if (!rst_n)       q_fast <= 1'b0;
        else if (data_in) q_fast <= ~q_fast;
    end
    always @(posedge clk_slow or negedge rst_n) begin
        if (!rst_n) begin
            b0 <= 1'b0; b1 <= 1'b0; q_slow <= 1'b0;
        end else begin
            b0 <= q_fast; b1 <= b0; q_slow <= b1;
        end
    end
    assign data_out = b1 ^ q_slow;
endmodule
