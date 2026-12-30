module RefModule (
    input  wire       clk,
    input  wire       rst_n,
    output reg  [3:0] gray_out
);
    // n = number of rising edges since reset release (mod 32);
    // gray_out = gray(n/2): changes every two clocks, 0001 after the 2nd edge.
    reg [4:0] cnt;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) cnt <= 5'd0;
        else        cnt <= cnt + 5'd1;
    end
    always @(*) gray_out = cnt[4:1] ^ (cnt[4:1] >> 1);
endmodule
