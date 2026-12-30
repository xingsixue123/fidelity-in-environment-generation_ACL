// Reference model: 24-bit -> 128-bit width converter, valid-only handshake, registered outputs,
// active-low asynchronous reset.
// The 24-bit inputs form a continuous bit stream (first input in the high bits); a 128-bit word is
// completed by the 6th, 11th and 16th input of every group of 16 inputs (counter value 5, 10, 15):
//   6th : 5 previous inputs (120 bits) + data_in[23:16]
//   11th: last 112 accumulated bits    + data_in[23:8]
//   16th: last 104 accumulated bits    + data_in[23:0]
module RefModule (
    input              clk,
    input              rst_n,
    input              valid_in,
    input      [23:0]  data_in,
    output reg         valid_out,
    output reg [127:0] data_out
);
    reg [3:0]   n;                       // valid inputs received, modulo 16
    reg [127:0] hist;                    // most recent 128 stream bits, newest input in the low 24 bits
    wire [151:0] cat = {hist, data_in};  // history followed by the current input

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            n         <= 4'd0;
            hist      <= 128'd0;
            valid_out <= 1'b0;
            data_out  <= 128'd0;
        end else begin
            valid_out <= 1'b0;
            if (valid_in) begin
                hist <= cat[127:0];
                n    <= n + 4'd1;
                if (n == 4'd5) begin
                    data_out  <= cat[143:16];
                    valid_out <= 1'b1;
                end else if (n == 4'd10) begin
                    data_out  <= cat[135:8];
                    valid_out <= 1'b1;
                end else if (n == 4'd15) begin
                    data_out  <= cat[127:0];
                    valid_out <= 1'b1;
                end
            end
        end
    end
endmodule
