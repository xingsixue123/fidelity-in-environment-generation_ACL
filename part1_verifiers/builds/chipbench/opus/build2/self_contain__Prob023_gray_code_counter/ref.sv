`timescale 1 ps/1 ps
// Reference: 4-bit Gray counter advancing every second clock: a toggle flag (0 after reset)
// enables the binary increment, gray_out = gray(bin) registered; after release gray_out becomes
// 0001 at the 2nd rising edge, 0011 at the 4th, ... Asynchronous active-low reset to 0.
module RefModule (
    input  wire       clk,
    input  wire       rst_n,
    output reg  [3:0] gray_out
);
    reg       flag;
    reg [3:0] bin;
    wire [3:0] bin_next = bin + 4'd1;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            flag <= 1'b0; bin <= 4'd0; gray_out <= 4'd0;
        end else begin
            flag <= ~flag;
            if (flag) begin
                bin      <= bin_next;
                gray_out <= bin_next ^ (bin_next >> 1);
            end
        end
    end
endmodule
