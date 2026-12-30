module RefModule (
    input  clk_fast,
    input  clk_slow,
    input  rst_n,
    input  data_in,
    output data_out
);
    // fast domain: toggle a flag at every clk_fast edge that samples data_in = 1 (level, not edge-detected)
    // slow domain: two-stage synchroniser + one more stage for change detection
    //   data_out = 1 from the 2nd until the 3rd clk_slow edge after the clk_fast edge that sampled data_in high
    reg Ref_flag;
    reg Ref_s1, Ref_s2, Ref_s3;

    always @(posedge clk_fast or negedge rst_n) begin
        if (!rst_n)       Ref_flag <= 1'b0;
        else if (data_in) Ref_flag <= ~Ref_flag;
    end

    always @(posedge clk_slow or negedge rst_n) begin
        if (!rst_n) begin
            Ref_s1 <= 1'b0;
            Ref_s2 <= 1'b0;
            Ref_s3 <= 1'b0;
        end else begin
            Ref_s1 <= Ref_flag;
            Ref_s2 <= Ref_s1;
            Ref_s3 <= Ref_s2;
        end
    end

    assign data_out = Ref_s2 ^ Ref_s3;
endmodule
