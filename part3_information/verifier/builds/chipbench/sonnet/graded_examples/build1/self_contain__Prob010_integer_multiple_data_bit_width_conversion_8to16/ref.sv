`timescale 1ns/1ps
`default_nettype wire
// 8-bit -> 16-bit width converter (two inputs per output), valid-only handshakes, registered outputs.
// First byte -> high 8 bits, second byte -> low 8 bits. valid_out / data_out change at the edge that samples the second
// byte (one cycle latency); valid_out is high for that one cycle, data_out holds until the next pair.
// rst_n: active-low ASYNCHRONOUS reset: valid_out = data_out = 0 and a pending first byte is discarded.
module RefModule (
    input             clk,
    input             rst_n,
    input             valid_in,
    input      [7:0]  data_in,
    output reg        valid_out,
    output reg [15:0] data_out
);
    reg       have;     // first byte of a pair is pending
    reg [7:0] first;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            valid_out <= 1'b0;
            data_out  <= 16'd0;
            have      <= 1'b0;
            first     <= 8'd0;
        end else begin
            valid_out <= 1'b0;
            if (valid_in) begin
                if (have) begin
                    data_out  <= {first, data_in};
                    valid_out <= 1'b1;
                    have      <= 1'b0;
                end else begin
                    first <= data_in;
                    have  <= 1'b1;
                end
            end
        end
    end
endmodule
