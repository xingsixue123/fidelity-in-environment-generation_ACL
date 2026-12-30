// Reference: toggle-flag pulse synchronizer.
//  clk_fast domain: flag toggles at every posedge where data_in==1 (level sampled)
//  clk_slow domain: 3-flop chain; data_out = s2 ^ s3 -> high from the 2nd until the 3rd clk_slow
//  posedge after the clk_fast edge that sampled data_in high.
module RefModule (
    input  clk_fast,
    input  clk_slow,
    input  rst_n,
    input  data_in,
    output data_out
);
    reg flag;
    reg s1, s2, s3;

    always @(posedge clk_fast or negedge rst_n) begin
        if (!rst_n) flag <= 1'b0;
        else if (data_in) flag <= ~flag;
    end

    always @(posedge clk_slow or negedge rst_n) begin
        if (!rst_n) begin
            s1 <= 1'b0; s2 <= 1'b0; s3 <= 1'b0;
        end else begin
            s1 <= flag;
            s2 <= s1;
            s3 <= s2;
        end
    end

    assign data_out = s2 ^ s3;
endmodule
