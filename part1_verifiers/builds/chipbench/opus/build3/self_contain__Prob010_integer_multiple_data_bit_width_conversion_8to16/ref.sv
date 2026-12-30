// Reference model: 8-bit -> 16-bit conversion. At the edge receiving the second byte of a pair,
// data_out <= {first, second} and valid_out = 1 for one cycle; data_out holds otherwise.
// Async active-low reset: valid_out = data_out = 0, a pending first byte is discarded.
module RefModule (
    input             clk,
    input             rst_n,
    input             valid_in,
    input      [7:0]  data_in,
    output reg        valid_out,
    output reg [15:0] data_out
);
    reg       have_first;
    reg [7:0] first;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            have_first <= 1'b0; first <= 8'd0; valid_out <= 1'b0; data_out <= 16'd0;
        end else begin
            valid_out <= 1'b0;
            if (valid_in) begin
                if (!have_first) begin
                    first <= data_in; have_first <= 1'b1;
                end else begin
                    have_first <= 1'b0; valid_out <= 1'b1; data_out <= {first, data_in};
                end
            end
        end
    end
endmodule
