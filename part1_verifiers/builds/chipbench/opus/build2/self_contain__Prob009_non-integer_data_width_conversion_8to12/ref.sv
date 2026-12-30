`timescale 1 ps/1 ps
// Reference: 8 -> 12 bit conversion in groups of three inputs (two outputs per group):
// 2nd input -> {b1, b2[7:4]}, 3rd input -> {b2[3:0], b3}; registered, valid_out one cycle,
// data_out holds between outputs. Asynchronous active-low reset (outputs 0, new group).
module RefModule (
    input  wire        clk,
    input  wire        rst_n,
    input  wire        valid_in,
    input  wire [7:0]  data_in,
    output reg         valid_out,
    output reg  [11:0] data_out
);
    reg [1:0] cnt;
    reg [7:0] b1, b2;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            cnt <= 2'd0; b1 <= 8'd0; b2 <= 8'd0; valid_out <= 1'b0; data_out <= 12'd0;
        end else begin
            valid_out <= 1'b0;
            if (valid_in) begin
                case (cnt)
                    2'd0: begin b1 <= data_in; cnt <= 2'd1; end
                    2'd1: begin b2 <= data_in; cnt <= 2'd2; valid_out <= 1'b1; data_out <= {b1, data_in[7:4]}; end
                    default: begin cnt <= 2'd0; valid_out <= 1'b1; data_out <= {b2[3:0], data_in}; end
                endcase
            end
        end
    end
endmodule
