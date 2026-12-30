// Reference model: 8-bit -> 16-bit data width converter (valid-only handshake).
// The first byte of each pair goes to data_out[15:8], the second to data_out[7:0].
// Output is registered: valid_out/data_out update on the clock edge that samples the second
// byte (one cycle latency); valid_out is high for exactly one cycle; data_out holds otherwise.
// Async active-low reset clears valid_out, data_out and a pending first byte.
module RefModule (
    input             clk,
    input             rst_n,
    input             valid_in,
    input      [7:0]  data_in,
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
