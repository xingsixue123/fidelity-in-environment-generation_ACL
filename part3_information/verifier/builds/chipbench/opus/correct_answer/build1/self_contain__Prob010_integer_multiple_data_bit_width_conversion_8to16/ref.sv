`timescale 1 ps/1 ps
`default_nettype wire

// Reference model: 8-bit -> 16-bit packing, first byte in the high half; registered, one cycle
// after the second byte; data_out holds.  rst_n asynchronous: outputs 0, pending byte dropped.
module RefModule (
    input             clk,
    input             rst_n,
    input             valid_in,
    input      [7:0]  data_in,
    output reg        valid_out,
    output reg [15:0] data_out
);
    reg       half;
    reg [7:0] hi;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            half <= 1'b0; hi <= 8'd0; valid_out <= 1'b0; data_out <= 16'd0;
        end else begin
            valid_out <= 1'b0;
            if (valid_in) begin
                if (!half) hi <= data_in;
                else begin data_out <= {hi, data_in}; valid_out <= 1'b1; end
                half <= !half;
            end
        end
    end
endmodule
