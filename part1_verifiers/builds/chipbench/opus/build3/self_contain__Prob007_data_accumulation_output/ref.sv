// Reference model: accumulate 4 received bytes, output the sum with valid/ready.
//  ready_a = !valid_b | ready_b (combinational); a byte is received at an edge with valid_a & ready_a.
//  data_out: first byte of a group loads it, later bytes add to it (updated at the receiving edge).
//  valid_b: set at the edge receiving the 4th byte, cleared at an edge with valid_b & ready_b.
// Not specified: data_out between reset and the first received byte ('x), sync vs async reset (the
// testbench does not compare while rst_n is low).
module RefModule (
    input        clk,
    input        rst_n,
    input  [7:0] data_in,
    input        valid_a,
    input        ready_b,
    output       ready_a,
    output reg   valid_b,
    output [9:0] data_out
);
    reg [1:0] cnt;
    reg [9:0] sum;
    reg       sum_known;
    wire      rx = valid_a & ready_a;

    assign ready_a  = ~valid_b | ready_b;
    assign data_out = sum_known ? sum : 10'bx;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            cnt <= 2'd0; sum <= 10'd0; sum_known <= 1'b0; valid_b <= 1'b0;
        end else begin
            if (rx) begin
                cnt       <= cnt + 2'd1;
                sum       <= (cnt == 2'd0) ? {2'b00, data_in} : sum + data_in;
                sum_known <= 1'b1;
            end
            if (rx && cnt == 2'd3)       valid_b <= 1'b1;
            else if (valid_b && ready_b) valid_b <= 1'b0;
        end
    end
endmodule
