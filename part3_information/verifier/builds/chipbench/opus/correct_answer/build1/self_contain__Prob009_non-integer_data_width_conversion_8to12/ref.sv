`timescale 1 ps/1 ps
`default_nettype wire

// Reference model: 8-bit -> 12-bit packing in groups of three inputs:
// 2nd input -> {b0, b1[7:4]}, 3rd input -> {b1[3:0], b2}; registered, valid_out one cycle,
// data_out holds.  rst_n asynchronous: outputs 0, the next input starts a new group.
module RefModule (
    input             clk,
    input             rst_n,
    input             valid_in,
    input      [7:0]  data_in,
    output reg        valid_out,
    output reg [11:0] data_out
);
    reg [1:0] k;
    reg [7:0] b0, b1;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            k <= 2'd0; b0 <= 8'd0; b1 <= 8'd0; valid_out <= 1'b0; data_out <= 12'd0;
        end else begin
            valid_out <= 1'b0;
            if (valid_in) begin
                if (k == 2'd0) begin
                    b0 <= data_in; k <= 2'd1;
                end else if (k == 2'd1) begin
                    b1 <= data_in; data_out <= {b0, data_in[7:4]}; valid_out <= 1'b1; k <= 2'd2;
                end else begin
                    data_out <= {b1[3:0], data_in}; valid_out <= 1'b1; k <= 2'd0;
                end
            end
        end
    end
endmodule
