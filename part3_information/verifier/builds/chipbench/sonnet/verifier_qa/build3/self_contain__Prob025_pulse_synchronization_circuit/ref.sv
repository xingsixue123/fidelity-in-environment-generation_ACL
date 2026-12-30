module RefModule (
    input  clk_fast,
    input  clk_slow,
    input  rst_n,       // active low, asynchronous
    input  data_in,
    output data_out
);
    // fast domain: toggle a flag at every clk_fast edge that samples data_in = 1 (level, no edge detection)
    reg flag;
    always @(posedge clk_fast or negedge rst_n) begin
        if (!rst_n)       flag <= 1'b0;
        else if (data_in) flag <= ~flag;
    end

    // slow domain: two-flop synchroniser + one more stage, pulse = change of the synchronised flag.
    // With S_k = k-th rising clk_slow edge after the toggling clk_fast edge: s1 changes at S1, s2 at S2, s3 at S3,
    // so data_out = s2 ^ s3 is high from S2 until S3.
    reg s1, s2, s3;
    always @(posedge clk_slow or negedge rst_n) begin
        if (!rst_n) begin
            s1 <= 1'b0; s2 <= 1'b0; s3 <= 1'b0;
        end else begin
            s1 <= flag; s2 <= s1; s3 <= s2;
        end
    end
    assign data_out = s2 ^ s3;
endmodule
