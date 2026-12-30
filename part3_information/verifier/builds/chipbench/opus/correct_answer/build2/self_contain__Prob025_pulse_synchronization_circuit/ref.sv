module RefModule (
    input  clk_fast,
    input  clk_slow,
    input  rst_n,      // active-low asynchronous reset
    input  data_in,
    output reg data_out
);
    // fast domain: toggle a level flag at every clk_fast rising edge with data_in = 1
    reg flag;
    always @(posedge clk_fast or negedge rst_n) begin
        if (!rst_n)       flag <= 1'b0;
        else if (data_in) flag <= ~flag;
    end

    // slow domain: 2-flop synchronizer + registered change detector
    reg s1, s2;
    always @(posedge clk_slow or negedge rst_n) begin
        if (!rst_n) begin
            s1       <= 1'b0;
            s2       <= 1'b0;
            data_out <= 1'b0;
        end else begin
            s1       <= flag;
            s2       <= s1;
            data_out <= s1 ^ s2;   // high from the 2nd to the 3rd slow edge after the fast edge
        end
    end
endmodule
