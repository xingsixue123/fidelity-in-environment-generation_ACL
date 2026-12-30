// Reference model: 8-bit -> 16-bit integer-multiple width converter (valid-only handshake).
// First byte of a pair goes to data_out[15:8], second byte to data_out[7:0].
// valid_out/data_out are registered: they appear right after the clock edge that samples the 2nd byte.
// Asynchronous active-low reset; a pending first byte is discarded by reset.
module RefModule (
    input         clk,
    input         rst_n,
    input         valid_in,
    input  [7:0]  data_in,
    output reg        valid_out,
    output reg [15:0] data_out
);
    reg       have_first;
    reg [7:0] first_byte;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            valid_out  <= 1'b0;
            data_out   <= 16'd0;
            have_first <= 1'b0;
            first_byte <= 8'd0;
        end else begin
            valid_out <= 1'b0;
            if (valid_in) begin
                if (have_first) begin
                    data_out   <= {first_byte, data_in};
                    valid_out  <= 1'b1;
                    have_first <= 1'b0;
                end else begin
                    first_byte <= data_in;
                    have_first <= 1'b1;
                end
            end
        end
    end
endmodule
