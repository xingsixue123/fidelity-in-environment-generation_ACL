`timescale 1 ps/1 ps
// Reference: 8 -> 16 bit conversion: 2nd input of a pair -> data_out <= {first, second},
// valid_out=1 for one cycle (registered, one cycle latency); data_out holds otherwise.
// Asynchronous active-low reset: outputs 0, pending first byte discarded.
module RefModule (
    input  wire        clk,
    input  wire        rst_n,
    input  wire        valid_in,
    input  wire [7:0]  data_in,
    output reg         valid_out,
    output reg  [15:0] data_out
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
