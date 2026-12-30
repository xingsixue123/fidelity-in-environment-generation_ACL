// Reference 8-bit -> 16-bit converter: first byte in the high half, second byte in the low half.
// valid_out / data_out are registered (one cycle of latency after the second byte); data_out holds between pairs.
// Asynchronous active-low reset clears everything including a pending first byte.
module RefModule (
    input        clk,
    input        rst_n,
    input        valid_in,
    input  [7:0] data_in,
    output reg   valid_out,
    output reg [15:0] data_out
);
    reg       have_first;
    reg [7:0] first_b;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            have_first <= 1'b0;
            first_b    <= 8'd0;
            valid_out  <= 1'b0;
            data_out   <= 16'd0;
        end else begin
            valid_out <= 1'b0;
            if (valid_in) begin
                if (!have_first) begin
                    first_b    <= data_in;
                    have_first <= 1'b1;
                end else begin
                    data_out   <= {first_b, data_in};
                    valid_out  <= 1'b1;
                    have_first <= 1'b0;
                end
            end
        end
    end
endmodule
