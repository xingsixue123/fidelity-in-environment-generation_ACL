module RefModule (
    input  clk_fast,
    input  clk_slow,
    input  rst_n,
    input  data_in,
    output data_out
);
    // fast domain: toggle a flag at every clk_fast edge that samples data_in high (level sampling)
    reg flag;
    always @(posedge clk_fast or negedge rst_n) begin
        if (!rst_n)       flag <= 1'b0;
        else if (data_in) flag <= ~flag;
    end

    // slow domain: two-flop synchroniser, registered change detector
    reg s1, s2, pulse;
    always @(posedge clk_slow or negedge rst_n) begin
        if (!rst_n) begin
            s1    <= 1'b0;
            s2    <= 1'b0;
            pulse <= 1'b0;
        end else begin
            s1    <= flag;
            s2    <= s1;
            pulse <= s1 ^ s2;      // high from the 2nd until the 3rd slow edge after the toggle
        end
    end
    assign data_out = pulse;
endmodule
