`default_nettype wire

module RefModule (
    input              clk,
    input              rst_n,
    input              valid_in,
    input       [7:0]  data_in,
    output reg         valid_out,
    output reg  [15:0] data_out
);
    reg       have;     // first byte of a pair is pending
    reg [7:0] first;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            valid_out <= 1'b0;
            data_out  <= 16'd0;
            have      <= 1'b0;
            first     <= 8'd0;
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
