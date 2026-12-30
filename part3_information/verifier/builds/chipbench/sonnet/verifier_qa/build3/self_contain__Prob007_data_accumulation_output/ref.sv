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
    // ready_a is low only while valid_b is high and ready_b is low (combinational).
    // An input is received at an edge where valid_a && ready_a. data_out is the running sum of the
    // current group (the first input of a group restarts it), updated at the edge that receives an input.
    // valid_b is set by the edge that receives the 4th input of a group and cleared at an edge where
    // valid_b && ready_b (a new 4th input at the same edge keeps it set).
    reg [1:0] cnt;
    assign ready_a = ~(valid_b & ~ready_b);
    wire take = valid_a & ready_a;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            cnt      <= 2'd0;
            valid_b  <= 1'b0;
            data_out <= 10'd0;
        end else begin
            if (take) begin
                data_out <= (cnt == 2'd0) ? {2'b00, data_in} : data_out + {2'b00, data_in};
                cnt      <= cnt + 2'd1;
            end
            if (take && cnt == 2'd3) valid_b <= 1'b1;
            else if (valid_b && ready_b) valid_b <= 1'b0;
        end
    end
endmodule
