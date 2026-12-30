// Reference: accumulate groups of 4 inputs; valid-ready on both sides.
// ready_a = !(valid_b && !ready_b) (combinational). data_out is the running sum,
// restarted by the first input of each group. Async active-low reset.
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
    assign ready_a = ~valid_b | ready_b;
    wire take = valid_a & ready_a;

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
            if (take && cnt == 2'd3)      valid_b <= 1'b1;
            else if (valid_b && ready_b)  valid_b <= 1'b0;
        end
    end
endmodule
