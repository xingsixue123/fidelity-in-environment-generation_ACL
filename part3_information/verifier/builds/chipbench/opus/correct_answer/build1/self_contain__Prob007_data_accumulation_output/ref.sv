`timescale 1 ps/1 ps
`default_nettype wire

// Reference model: sum of every 4 accepted 8-bit inputs, valid/ready on both sides.
//  ready_a = !(valid_b && !ready_b)
//  an input is accepted at an edge with valid_a && ready_a; data_out shows the running sum from
//  the edge after each accepted input (the first input of a group restarts the sum);
//  the 4th input raises valid_b, which falls at an edge with ready_b (unless a new group of 4
//  completes at that edge).
//  After reset data_out is not specified until the first accepted input -> X (don't care).
//  Reset style is not specified (the testbench does not compare until the first edge in reset).
module RefModule (
    input            clk,
    input            rst_n,
    input      [7:0] data_in,
    input            valid_a,
    input            ready_b,
    output           ready_a,
    output reg       valid_b,
    output reg [9:0] data_out
);
    reg [1:0] n_in;
    assign ready_a = !(valid_b && !ready_b);
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            n_in <= 2'd0; valid_b <= 1'b0; data_out <= 10'bx;
        end else begin
            if (valid_b && ready_b) valid_b <= 1'b0;
            if (valid_a && ready_a) begin
                data_out <= ((n_in == 2'd0) ? 10'd0 : data_out) + {2'b00, data_in};
                n_in     <= n_in + 2'd1;
                if (n_in == 2'd3) valid_b <= 1'b1;
            end
        end
    end
endmodule
