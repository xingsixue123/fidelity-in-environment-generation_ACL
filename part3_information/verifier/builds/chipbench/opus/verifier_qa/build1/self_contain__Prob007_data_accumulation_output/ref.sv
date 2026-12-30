// Reference: accumulate groups of 4 inputs (valid/ready on both sides).
// ready_a = !valid_b || ready_b (combinational). On each accepted input data_out is updated at the
// edge (first input of a group restarts the sum). valid_b rises at the edge accepting the 4th input
// and falls at an edge with ready_b=1. Async active-low reset.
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
    reg [1:0] cnt;
    assign ready_a = !valid_b || ready_b;
    wire acc = valid_a && ready_a;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            cnt      <= 2'd0;
            valid_b  <= 1'b0;
            data_out <= 10'd0;
        end else begin
            if (acc) begin
                cnt      <= cnt + 2'd1;
                data_out <= (cnt == 2'd0) ? {2'b00, data_in} : data_out + {2'b00, data_in};
            end
            if (acc && cnt == 2'd3)       valid_b <= 1'b1;
            else if (valid_b && ready_b)  valid_b <= 1'b0;
        end
    end
endmodule
