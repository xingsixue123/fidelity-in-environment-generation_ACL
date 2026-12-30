`timescale 1ns/1ps
`default_nettype wire
// 24-bit -> 128-bit width converter, valid-only handshakes, registered outputs.
// 16 inputs (384 bits) make three 128-bit words, so word boundaries cut through the 24-bit inputs.
// A running shift register takes every valid input (first input ends up in the high bits). On the 6th, 11th and 16th
// input of a 16-input period (counter values 5, 10, 15) the output word is formed from the accumulated bits plus
// data_in[23:16] / data_in[23:8] / data_in[23:0]; valid_out is high for the one cycle after that edge and data_out
// holds the word until the next one. rst_n: active-low ASYNCHRONOUS reset clearing outputs, counter and accumulator.
module RefModule (
    input              clk,
    input              rst_n,
    input              valid_in,
    input      [23:0]  data_in,
    output reg         valid_out,
    output reg [127:0] data_out
);
    reg [127:0] sh;    // running shift register (newest input in the low 24 bits)
    reg [3:0]   cnt;   // valid inputs received, modulo 16

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            valid_out <= 1'b0;
            data_out  <= 128'd0;
            sh        <= 128'd0;
            cnt       <= 4'd0;
        end else begin
            valid_out <= 1'b0;
            if (valid_in) begin
                sh  <= {sh[103:0], data_in};
                cnt <= cnt + 4'd1;
                case (cnt)
                    4'd5:  begin data_out <= {sh[119:0], data_in[23:16]}; valid_out <= 1'b1; end  // 120 + 8 bits
                    4'd10: begin data_out <= {sh[111:0], data_in[23:8]};  valid_out <= 1'b1; end  // 112 + 16 bits
                    4'd15: begin data_out <= {sh[103:0], data_in};        valid_out <= 1'b1; end  // 104 + 24 bits
                    default: ;
                endcase
            end
        end
    end
endmodule
