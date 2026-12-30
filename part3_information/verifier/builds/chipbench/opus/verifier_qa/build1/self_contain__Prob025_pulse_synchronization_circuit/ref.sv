// Reference: pulse synchroniser. A flag toggles at every clk_fast edge sampling data_in=1; it is
// synchronised by two clk_slow flip-flops and edge-detected against a third, so data_out is 1 from
// the 2nd to the 3rd clk_slow rising edge after that clk_fast edge. Async active-low reset.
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
        if (!rst_n)       flag <= 1'b0;
        else if (data_in) flag <= ~flag;
    end
    always @(posedge clk_slow or negedge rst_n) begin
        if (!rst_n) begin
            s1 <= 1'b0; s2 <= 1'b0; s3 <= 1'b0;
        end else begin
            s1 <= flag; s2 <= s1; s3 <= s2;
        end
    end
    assign data_out = s2 ^ s3;
endmodule
