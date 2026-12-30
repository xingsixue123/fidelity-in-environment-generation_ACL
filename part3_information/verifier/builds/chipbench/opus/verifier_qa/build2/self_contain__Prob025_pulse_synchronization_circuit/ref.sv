`default_nettype wire
module RefModule (
    input  clk_fast,
    input  clk_slow,
    input  rst_n,
    input  data_in,
    output data_out
);
    reg q;            // toggle flag in the fast domain
    reg s1, s2, s3;   // synchroniser + edge detector in the slow domain
    always @(posedge clk_fast or negedge rst_n) begin
        if (!rst_n)       q <= 1'b0;
        else if (data_in) q <= ~q;
    end
    always @(posedge clk_slow or negedge rst_n) begin
        if (!rst_n) begin
            s1 <= 1'b0; s2 <= 1'b0; s3 <= 1'b0;
        end else begin
            s1 <= q; s2 <= s1; s3 <= s2;
        end
    end
    assign data_out = s2 ^ s3;
endmodule
