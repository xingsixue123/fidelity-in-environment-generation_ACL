// Reference accumulator: sums every 4 accepted inputs (valid_a && ready_a) with valid/ready handshakes on both sides.
//  - ready_a = !valid_b | ready_b  (low only while valid_b is high and ready_b is low), combinational
//  - data_out is a register showing the running sum: the first input of a group restarts the sum, every accepted input
//    updates it at the clock edge; the 4th input completes the group and sets valid_b in the same edge
//  - valid_b stays high until an edge where ready_b is high (unless the next group is completed on the same edge)
//  - asynchronous active-low reset clears everything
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
    reg  [1:0] cnt;
    wire       take = valid_a & ready_a;

    assign ready_a = ~valid_b | ready_b;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            cnt      <= 2'd0;
            valid_b  <= 1'b0;
            data_out <= 10'd0;
        end else begin
            if (take) begin
                cnt      <= cnt + 2'd1;
                data_out <= (cnt == 2'd0) ? {2'b00, data_in} : data_out + {2'b00, data_in};
            end
            if (take && cnt == 2'd3) valid_b <= 1'b1;
            else if (ready_b)        valid_b <= 1'b0;
        end
    end
endmodule
