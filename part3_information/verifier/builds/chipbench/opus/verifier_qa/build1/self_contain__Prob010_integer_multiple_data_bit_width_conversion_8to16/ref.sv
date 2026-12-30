// Reference: 8-bit to 16-bit conversion (first byte high). Output registered at the edge receiving
// the 2nd byte; data_out holds otherwise. Async active-low reset discards a pending byte.
module RefModule (
    input             clk,
    input             rst_n,
    input             valid_in,
    input      [7:0]  data_in,
    output reg        valid_out,
    output reg [15:0] data_out
);
    reg       have;
    reg [7:0] hi;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            have      <= 1'b0;
            hi        <= 8'd0;
            valid_out <= 1'b0;
            data_out  <= 16'd0;
        end else begin
            valid_out <= 1'b0;
            if (valid_in) begin
                if (!have) begin
                    hi   <= data_in;
                    have <= 1'b1;
                end else begin
                    have      <= 1'b0;
                    valid_out <= 1'b1;
                    data_out  <= {hi, data_in};
                end
            end
        end
    end
endmodule
