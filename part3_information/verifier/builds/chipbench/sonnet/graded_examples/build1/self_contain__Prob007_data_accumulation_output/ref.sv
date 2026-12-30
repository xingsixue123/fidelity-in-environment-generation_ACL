`timescale 1ns/1ps
`default_nettype wire
// Accumulates every 4 accepted 8-bit inputs into a 10-bit sum (valid/ready on both sides).
//  - ready_a = !(valid_b && !ready_b)  (combinational): low only while the finished sum waits for the consumer
//  - an input is accepted at a clock edge where valid_a && ready_a
//  - data_out is a register holding the running sum: it is loaded with data_in on the first input of a group
//    (restart) and with data_out + data_in on the 2nd..4th; it only changes when an input is accepted
//  - valid_b is set by the edge that accepts the 4th input and cleared by an edge with valid_b && ready_b
//    (an edge that also accepts the first input of the next group keeps the transfer going without bubble)
//  - rst_n: active-low reset (async here); valid_b = 0, count = 0, data_out = 0
module RefModule (
    input        clk,
    input        rst_n,
    input  [7:0] data_in,
    input        valid_a,
    input        ready_b,
    output       ready_a,
    output reg   valid_b,
    output reg [9:0] data_out
);
    reg [1:0] cnt;                       // inputs of the current group accepted so far (0..3)
    wire take = valid_a & ready_a;
    assign ready_a = ~valid_b | ready_b;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            cnt      <= 2'd0;
            valid_b  <= 1'b0;
            data_out <= 10'd0;
        end else begin
            if (valid_b && ready_b) valid_b <= 1'b0;
            if (take) begin
                data_out <= (cnt == 2'd0) ? {2'b00, data_in} : data_out + {2'b00, data_in};
                cnt      <= cnt + 2'd1;           // wraps 3 -> 0
                if (cnt == 2'd3) valid_b <= 1'b1;
            end
        end
    end
endmodule
