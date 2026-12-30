// Reference model: toggle-based pulse synchroniser (clk_fast -> clk_slow), async active-low reset.
//  * fast domain: every clk_fast edge with data_in == 1 (level sampled) toggles `tog`
//  * slow domain: 2-flop synchroniser (s1, s2) + delay stage s3; data_out = s2 ^ s3
//    => data_out is 1 from the 2nd until the 3rd clk_slow rising edge after the clk_fast edge that sampled data_in high.
module RefModule (
    input  clk_fast,
    input  clk_slow,
    input  rst_n,
    input  data_in,
    output data_out
);
    reg tog;
    reg s1, s2, s3;

    always @(posedge clk_fast or negedge rst_n) begin
        if (!rst_n)       tog <= 1'b0;
        else if (data_in) tog <= ~tog;
    end

    always @(posedge clk_slow or negedge rst_n) begin
        if (!rst_n) begin
            s1 <= 1'b0;
            s2 <= 1'b0;
            s3 <= 1'b0;
        end else begin
            s1 <= tog;
            s2 <= s1;
            s3 <= s2;
        end
    end

    assign data_out = s2 ^ s3;
endmodule
