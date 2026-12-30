// Reference: 4-bit Gray counter advancing every second clock (first 0001 at the 2nd edge after
// reset release). Async active-low reset.
module RefModule (
    input            clk,
    input            rst_n,
    output reg [3:0] gray_out
);
    reg [3:0] bin;
    reg       tog;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            bin <= 4'd0;
            tog <= 1'b0;
        end else begin
            tog <= ~tog;
            if (tog) bin <= bin + 4'd1;
        end
    end
    always @(*) gray_out = bin ^ (bin >> 1);
endmodule
