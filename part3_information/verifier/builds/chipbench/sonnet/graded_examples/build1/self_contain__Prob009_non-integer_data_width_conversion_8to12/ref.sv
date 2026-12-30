`timescale 1ns/1ps
`default_nettype wire
// 8-bit -> 12-bit width converter, valid-only handshakes, registered outputs.
// Groups of three bytes b0 b1 b2 give two 12-bit words: {b0, b1[7:4]} on the 2nd input and {b1[3:0], b2} on the 3rd.
// valid_out is high for the one cycle after the edge that samples the 2nd / 3rd input; data_out holds between outputs.
// rst_n: active-low ASYNCHRONOUS reset: valid_out = data_out = 0, group restarts, pending bytes discarded.
module RefModule (
    input             clk,
    input             rst_n,
    input             valid_in,
    input      [7:0]  data_in,
    output reg        valid_out,
    output reg [11:0] data_out
);
    reg [1:0] cnt;      // position inside the group of three (0,1,2)
    reg [7:0] first, second;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            valid_out <= 1'b0;
            data_out  <= 12'd0;
            cnt       <= 2'd0;
            first     <= 8'd0;
            second    <= 8'd0;
        end else begin
            valid_out <= 1'b0;
            if (valid_in) begin
                case (cnt)
                    2'd0: begin first <= data_in; cnt <= 2'd1; end
                    2'd1: begin
                        second    <= data_in;
                        data_out  <= {first, data_in[7:4]};
                        valid_out <= 1'b1;
                        cnt       <= 2'd2;
                    end
                    default: begin
                        data_out  <= {second[3:0], data_in};
                        valid_out <= 1'b1;
                        cnt       <= 2'd0;
                    end
                endcase
            end
        end
    end
endmodule
