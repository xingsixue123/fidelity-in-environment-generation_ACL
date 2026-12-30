`timescale 1 ps/1 ps
// Reference: accumulate groups of 4 inputs with valid/ready on both sides.
//  ready_a = !(valid_b && !ready_b)                          (combinational)
//  input accepted at a rising edge with valid_a && ready_a; data_out <= data_in for the first
//  input of a group, data_out + data_in otherwise (running sum visible after every input)
//  the 4th input sets valid_b; valid_b clears at an edge with valid_b && ready_b (unless a new
//  group completes on that edge). Reset (active low) clears count, valid_b and data_out.
module RefModule (
    input  wire       clk,
    input  wire       rst_n,
    input  wire [7:0] data_in,
    input  wire       valid_a,
    input  wire       ready_b,
    output wire       ready_a,
    output reg        valid_b,
    output reg  [9:0] data_out
);
    reg [1:0] cnt;
    assign ready_a = !(valid_b && !ready_b);
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            cnt <= 2'd0; valid_b <= 1'b0; data_out <= 10'd0;
        end else begin
            if (valid_a && ready_a) begin
                data_out <= (cnt == 2'd0) ? {2'b00, data_in} : data_out + data_in;
                cnt      <= cnt + 2'd1;
            end
            if (valid_a && ready_a && cnt == 2'd3) valid_b <= 1'b1;
            else if (valid_b && ready_b)            valid_b <= 1'b0;
        end
    end
endmodule
