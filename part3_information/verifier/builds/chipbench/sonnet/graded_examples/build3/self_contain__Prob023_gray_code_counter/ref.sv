// Reference model: 4-bit Gray code counter that advances every two clock cycles.
//  After reset (async, active low) gray_out = 0000.  With n = number of rising clk edges seen with rst_n high:
//  gray_out = Gray( (n >> 1) mod 16 ).  So 0001 appears at the 2nd edge, 0011 at the 4th edge, ... and the
//  sequence repeats after 32 edges.
module RefModule (
    input  clk,
    input  rst_n,
    output reg [3:0] gray_out
);
    reg [4:0] n;
    wire [4:0] n_next = n + 5'd1;
    wire [3:0] b_next = n_next[4:1];

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            n        <= 5'd0;
            gray_out <= 4'd0;
        end else begin
            n        <= n_next;
            gray_out <= b_next ^ (b_next >> 1);
        end
    end
endmodule
