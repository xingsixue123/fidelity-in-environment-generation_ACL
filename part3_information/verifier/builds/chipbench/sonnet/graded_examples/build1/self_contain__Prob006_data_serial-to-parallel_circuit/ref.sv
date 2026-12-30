`timescale 1ns/1ps
`default_nettype wire
// Serial-to-parallel converter, 1 bit -> 6 bits, LSB first.
// rst_n is an active-low ASYNCHRONOUS reset: all outputs 0, partial word discarded.
// ready_a is a register: 0 in reset, becomes 1 at the first clock edge after reset release, then stays 1.
// A bit is received only at an edge where valid_a && ready_a. data_b / valid_b are registered.
module RefModule (
    input            clk,
    input            rst_n,
    input            valid_a,
    input            data_a,
    output reg       ready_a,
    output reg       valid_b,
    output reg [5:0] data_b
);
    reg [2:0] cnt;   // bits of the current word received so far (0..5)
    reg [4:0] sh;    // first five bits of the current word, first bit in sh[0]

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            ready_a <= 1'b0;
            valid_b <= 1'b0;
            data_b  <= 6'd0;
            cnt     <= 3'd0;
            sh      <= 5'd0;
        end else begin
            ready_a <= 1'b1;
            valid_b <= 1'b0;
            if (valid_a && ready_a) begin
                if (cnt == 3'd5) begin
                    data_b  <= {data_a, sh};   // sixth bit becomes the MSB
                    valid_b <= 1'b1;
                    cnt     <= 3'd0;
                end else begin
                    sh  <= {data_a, sh[4:1]};  // first bit ends up in sh[0]
                    cnt <= cnt + 3'd1;
                end
            end
        end
    end
endmodule
