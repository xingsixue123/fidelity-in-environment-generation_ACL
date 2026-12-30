// Reference model: 24-bit -> 128-bit non-integer width converter (valid-only handshake).
// Registered outputs; asynchronous active-low reset.
module RefModule (
    input              clk,
    input              rst_n,
    input              valid_in,
    input      [23:0]  data_in,
    output reg         valid_out,
    output reg [127:0] data_out
);
    reg [127:0] hist;   // running shift register of previously accepted inputs (newest in LSBs)
    reg [3:0]   cnt;    // valid inputs accepted so far, modulo 16

    // stream window: all accumulated bits followed by the current input
    wire [151:0] win = {hist, data_in};

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            valid_out <= 1'b0;
            data_out  <= 128'd0;
            hist      <= 128'd0;
            cnt       <= 4'd0;
        end else begin
            valid_out <= 1'b0;
            if (valid_in) begin
                hist <= win[127:0];
                cnt  <= cnt + 4'd1;
                // 6th, 11th and 16th valid input complete a 128-bit word
                if (cnt == 4'd5) begin
                    data_out  <= win[143:16];   // {120 accumulated bits, data_in[23:16]}
                    valid_out <= 1'b1;
                end else if (cnt == 4'd10) begin
                    data_out  <= win[135:8];    // {112 accumulated bits, data_in[23:8]}
                    valid_out <= 1'b1;
                end else if (cnt == 4'd15) begin
                    data_out  <= win[127:0];    // {104 accumulated bits, data_in[23:0]}
                    valid_out <= 1'b1;
                end
            end
        end
    end
endmodule
