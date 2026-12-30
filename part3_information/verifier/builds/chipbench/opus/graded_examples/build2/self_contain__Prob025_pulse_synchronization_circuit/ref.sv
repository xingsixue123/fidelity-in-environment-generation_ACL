module RefModule (
    input  clk_fast,
    input  clk_slow,
    input  rst_n,
    input  data_in,
    output data_out
);
    // fast domain: toggle flag at every clk_fast edge that samples data_in = 1
    reg q_fast;
    always @(posedge clk_fast or negedge rst_n) begin
        if (!rst_n)       q_fast <= 1'b0;
        else if (data_in) q_fast <= ~q_fast;
    end

    // slow domain: 2-flop synchronizer + one more flop for edge detection
    reg q_s0, q_s1, q_s2;
    always @(posedge clk_slow or negedge rst_n) begin
        if (!rst_n) begin
            q_s0 <= 1'b0;
            q_s1 <= 1'b0;
            q_s2 <= 1'b0;
        end else begin
            q_s0 <= q_fast;
            q_s1 <= q_s0;
            q_s2 <= q_s1;
        end
    end

    assign data_out = q_s1 ^ q_s2;
endmodule
