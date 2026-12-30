`timescale 1 ps/1 ps
`default_nettype wire

// Reference model: 24-bit -> 128-bit stream packing (16 inputs = 3 outputs).
// Inputs are shifted into a bit stream; at the 6th/11th/16th valid input (count 5/10/15 mod 16)
// the 128 most recent stream bits ending at data_in[23:16] / [23:8] / [23:0] are registered into
// data_out and valid_out is high for one cycle.  rst_n asynchronous: clears everything.
module RefModule (
    input              clk,
    input              rst_n,
    input              valid_in,
    input      [23:0]  data_in,
    output reg         valid_out,
    output reg [127:0] data_out
);
    reg [127:0] hist;    // previous inputs, newest in the low bits
    reg [3:0]   n;
    wire [151:0] stream = {hist, data_in};
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            valid_out <= 1'b0; data_out <= 128'd0; hist <= 128'd0; n <= 4'd0;
        end else begin
            valid_out <= 1'b0;
            if (valid_in) begin
                hist <= stream[127:0];
                n    <= n + 4'd1;
                if (n == 4'd5)  begin data_out <= stream[143:16]; valid_out <= 1'b1; end
                if (n == 4'd10) begin data_out <= stream[135:8];  valid_out <= 1'b1; end
                if (n == 4'd15) begin data_out <= stream[127:0];  valid_out <= 1'b1; end
            end
        end
    end
endmodule
