// Reference model: 8-bit to 16-bit converter: pairs {first, second}, output registered one cycle after the
// edge receiving the second byte, valid_out high for one cycle, data_out holds (0 after reset).
// Asynchronous active-low reset discards a pending first byte.
module RefModule (
    input             clk,
    input             rst_n,
    input             valid_in,
    input      [7:0]  data_in,
    output reg        valid_out,
    output reg [15:0] data_out
);
    reg       have;
    reg [7:0] first;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            have <= 1'b0; first <= 8'd0; valid_out <= 1'b0; data_out <= 16'd0;
        end else begin
            valid_out <= 1'b0;
            if (valid_in) begin
                if (!have) first <= data_in;
                else begin data_out <= {first, data_in}; valid_out <= 1'b1; end
                have <= !have;
            end
        end
    end
endmodule
