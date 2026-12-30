// Reference model: 8-bit -> 12-bit non-integer width converter (valid-only handshake).
// Groups of three input bytes produce two 12-bit words:
//   2nd input of a group -> {byte0, byte1[7:4]}
//   3rd input of a group -> {byte1[3:0], byte2}
// Registered outputs; asynchronous active-low reset.
module RefModule (
    input         clk,
    input         rst_n,
    input         valid_in,
    input  [7:0]  data_in,
    output reg        valid_out,
    output reg [11:0] data_out
);
    reg [1:0] phase;    // 0: expecting 1st byte, 1: expecting 2nd, 2: expecting 3rd
    reg [15:0] pend;    // pending bytes of the current group (byte0 in [15:8], byte1 in [7:0])

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            valid_out <= 1'b0;
            data_out  <= 12'd0;
            phase     <= 2'd0;
            pend      <= 16'd0;
        end else begin
            valid_out <= 1'b0;
            if (valid_in) begin
                if (phase == 2'd0) begin
                    pend[15:8] <= data_in;
                    phase      <= 2'd1;
                end else if (phase == 2'd1) begin
                    pend[7:0]  <= data_in;
                    data_out   <= {pend[15:8], data_in[7:4]};
                    valid_out  <= 1'b1;
                    phase      <= 2'd2;
                end else begin
                    data_out   <= {pend[3:0], data_in};
                    valid_out  <= 1'b1;
                    phase      <= 2'd0;
                end
            end
        end
    end
endmodule
