// Reference: toggle-flag pulse synchroniser.
//  fast domain: flag <= flag ^ data_in at every clk_fast rising edge (level sampled)
//  slow domain: s1 <= flag; s2 <= s1; s3 <= s2;  data_out = s2 ^ s3
//  -> data_out is 1 from the 2nd to the 3rd clk_slow rising edge after the clk_fast edge that
//     sampled data_in = 1. Asynchronous active-low reset of everything (data_out = 0 while low).
module RefModule (
    input  clk_fast,
    input  clk_slow,
    input  rst_n,
    input  data_in,
    output data_out
);
    reg flag, s1, s2, s3;
    always @(posedge clk_fast or negedge rst_n) begin
        if (!rst_n) flag <= 1'b0;
        else        flag <= flag ^ data_in;
    end
    always @(posedge clk_slow or negedge rst_n) begin
        if (!rst_n) begin s1 <= 1'b0; s2 <= 1'b0; s3 <= 1'b0; end
        else        begin s1 <= flag; s2 <= s1; s3 <= s2; end
    end
    assign data_out = s2 ^ s3;
endmodule
