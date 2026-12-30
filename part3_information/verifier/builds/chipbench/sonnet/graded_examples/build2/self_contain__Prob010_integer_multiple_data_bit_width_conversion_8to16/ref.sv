// Reference: 8-bit -> 16-bit width converter. First byte of each pair goes to data_out[15:8], second to data_out[7:0].
// Outputs are registered: after the edge that samples the second byte, data_out updates and valid_out is high for one cycle.
// data_out holds otherwise. Async active-low reset clears valid_out/data_out and discards a pending first byte.
module RefModule (
    input         clk,
    input         rst_n,
    input         valid_in,
    input  [7:0]  data_in,
    output reg    valid_out,
    output reg [15:0] data_out
);
    reg       have;
    reg [7:0] first;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            have      <= 1'b0;
            first     <= 8'd0;
            valid_out <= 1'b0;
            data_out  <= 16'd0;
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
